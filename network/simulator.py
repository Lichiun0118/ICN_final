"""A queue adds delay to packets without blocking the caller."""
import heapq
from itertools import count
import random

from shared import config as C


class Simulator:
    def __init__(self, enabled=False, delay=0, loss=0, reorder=False, seed=None):
        if delay not in C.SIM_DELAYS or loss not in C.SIM_LOSSES:
            raise ValueError("Unsupported simulation preset")
        self.delay = delay / 1000 if enabled else 0
        self.loss = loss / 100 if enabled else 0
        self.reorder = enabled and reorder
        self.random = random.Random(seed)
        self.queue = []
        self.order = count()
        self.dropped = 0

    def submit(self, now, callback, *args):
        if not (self.delay or self.loss or self.reorder):
            callback(*args)
            return
        if self.random.random() < self.loss:
            self.dropped += 1
            return
        extra = 0.0
        if self.reorder and self.random.random() < C.SIM_REORDER_CHANCE:
            extra = C.SIM_REORDER_EXTRA
        heapq.heappush(self.queue, (now + self.delay + extra, next(self.order), callback, args))

    def pump(self, now):
        while self.queue and self.queue[0][0] <= now:
            _, _, callback, args = heapq.heappop(self.queue)
            callback(*args)
