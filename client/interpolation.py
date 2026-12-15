from collections import deque

from shared import config as C


class Interpolation:
    def __init__(self):
        self.states = deque(maxlen=32)
        self.offset = None
        self.target = None  # match time in ms the last sample showed
        self.samples = self.starved = 0

    def push(self, state, now):
        self.states.append(state)
        clock_offset = now - state["time"] / 1000
        # Follow the fastest recent delivery path and slowly track clock drift.
        self.offset = clock_offset if self.offset is None else min(clock_offset, self.offset + 0.001)

    @property
    def starved_pct(self):
        return self.starved * 100 / self.samples if self.samples else 0.0

    def sample(self, now):
        if not self.states:
            return None
        target = (now - self.offset - C.INTERPOLATION_DELAY) * 1000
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
