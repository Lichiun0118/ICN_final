"""Recent network measurements for the live graphs (F3)."""
from collections import deque

SPAN = 30.0  # seconds shown
STEP = 0.25  # seconds between samples
LOSS_WINDOW = 2.0  # loss is measured over the last 2 s, not since the match began


class NetworkHistory:
    def __init__(self):
        self.samples = deque(maxlen=round(SPAN / STEP) + 1)  # (time, rtt ms, loss %, interp ms)
        self.next_sample = 0.0
        self.counts = deque()  # (time, frames expected, frames received)
        self.counter = None

    def loss(self, now, snapshots):
        if snapshots is not self.counter:  # a new match starts counting again
            self.counter = snapshots
            self.counts.clear()
        if snapshots.first is None:
            return None
        self.counts.append((now, snapshots.high - snapshots.first, snapshots.unique))
        while len(self.counts) > 2 and self.counts[1][0] <= now - LOSS_WINDOW:
            self.counts.popleft()
        _, expected, unique = self.counts[0]
        expected, unique = self.counts[-1][1] - expected, self.counts[-1][2] - unique
        if expected <= 0:
            return None
        return max(0.0, min(100.0, (expected - unique) * 100 / expected))

    def sample(self, now, client, playing):
        if now < self.next_sample:
            return
        self.next_sample = max(self.next_sample + STEP, now)
        loss = self.loss(now, client.stats.snapshots) if playing else None
        interp = client.interpolation.delay * 1000 if playing else None
        self.samples.append((now, client.latency.current, loss, interp))

    def series(self, index, now):
        """(seconds ago, value) for one measurement, skipping gaps."""
        return [(now - row[0], row[index]) for row in self.samples
                if row[index] is not None and now - row[0] <= SPAN]
