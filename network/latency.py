from collections import deque

from shared import config as C


class Latency:
    def __init__(self):
        self.pending = {}
        self.samples = deque(maxlen=120)
        self.sequence = 0

    def ping(self, now):
        self.pending = {key: sent for key, sent in self.pending.items()
                        if now - sent < C.CONNECTION_TIMEOUT}
        self.sequence += 1
        self.pending[self.sequence] = now
        return self.sequence

    def pong(self, key, now):
        sent = self.pending.pop(key, None)
        if sent is not None:
            self.samples.append(max(0.0, (now - sent) * 1000))

    @property
    def current(self):
        return self.samples[-1] if self.samples else None

    @property
    def average(self):
        return sum(self.samples) / len(self.samples) if self.samples else None
