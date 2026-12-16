from collections import deque

from shared import config as C


class Interpolation:
    def __init__(self, adaptive=None, delay=None):
        self.states = deque(maxlen=32)
        self.offset = None
        self.target = None  # match time in ms the last sample showed
        self.samples = self.starved = 0
        self.adaptive = C.INTERP_ADAPTIVE if adaptive is None else adaptive
        # Seconds the drawing runs behind the server: a fixed value, or the adaptive start.
        self.delay = C.INTERPOLATION_DELAY if delay is None else delay
        self.needs = deque(maxlen=C.INTERP_WINDOW)
        self.last_sample = None

    def push(self, state, now):
        clock_offset = now - state["time"] / 1000
        # Follow the fastest recent delivery path and slowly track clock drift.
        self.offset = clock_offset if self.offset is None else min(clock_offset, self.offset + 0.001)
        if self.states:
            # Right before this snapshot arrived, the newest one in hand was states[-1]. To
            # never run out, the drawing had to be at least this far behind. It covers the
            # snapshot interval, delivery jitter and any lost snapshots in between.
            self.needs.append(now - self.offset - self.states[-1]["time"] / 1000)
        self.states.append(state)

    @property
    def wanted_delay(self):
        if len(self.needs) < 10:
            return C.INTERPOLATION_DELAY
        # Cover 90% of the last 3 s of deliveries. Covering every one would let rare late
        # or lost snapshots on a bad network add ~60 ms for only a few % fewer holds.
        needs = sorted(self.needs)
        need = needs[min(len(needs) - 1, int(C.INTERP_PERCENTILE * len(needs)))] + C.INTERP_MARGIN
        return max(C.INTERP_MIN, min(C.INTERP_MAX, need))

    def adapt(self, now):
        step = 0.0 if self.last_sample is None else max(0.0, min(0.1, now - self.last_sample))
        self.last_sample = now
        if not self.adaptive:
            return
        wanted = self.wanted_delay
        # Lower slowly so the others only play ~3% fast for a moment; raise quickly to stop holds.
        if wanted > self.delay:
            self.delay = min(wanted, self.delay + C.INTERP_RAISE * step)
        else:
            self.delay = max(wanted, self.delay - C.INTERP_LOWER * step)

    @property
    def starved_pct(self):
        return self.starved * 100 / self.samples if self.samples else 0.0

    def sample(self, now):
        if not self.states:
            return None
        self.adapt(now)
        target = (now - self.offset - self.delay) * 1000
        self.target = target
        self.samples += 1
        # Starved: the newest snapshot is already in the past, so the drawing holds still.
        if target > self.states[-1]["time"]:
            self.starved += 1
        while len(self.states) > 2 and self.states[1]["time"] <= target:
            self.states.popleft()
        left = self.states[0]
        if len(self.states) == 1 or target <= left["time"]:
            return left
        right = self.states[1]
        if target >= right["time"]:
            return right
        fraction = (target - left["time"]) / (right["time"] - left["time"])

        def blend(a, b):
            return a + (b - a) * fraction

        old = {p[0]: p for p in left["p"]}
        rows = []
        for p in right["p"]:
            previous = old.get(p[0], p)
            rows.append([p[0], blend(previous[1], p[1]), blend(previous[2], p[2]), *p[3:]])
        return {**right, "p": rows,
                "zone": [blend(a, b) for a, b in zip(left["zone"], right["zone"])]}
