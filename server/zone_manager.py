import math

from shared import config as C


class Zone:
    def __init__(self, duration, rng):
        self.rng = rng
        self.scale = duration / C.ZONE_STAGES[-1][1]
        self.index = 0
        self.origin = self.target = (C.MAP_WIDTH / 2, C.MAP_HEIGHT / 2, C.ZONE_STAGES[0][2])
        self.current = self.origin

    @property
    def ends(self):
        return C.ZONE_STAGES[self.index][1] * self.scale

    def update(self, elapsed):
        changed = False
        while self.index < len(C.ZONE_STAGES) - 1 and elapsed >= self.ends:
            self.index += 1
            self.origin = self.target
            ox, oy, _ = self.origin
            new_radius = C.ZONE_STAGES[self.index][2]
            self.target = ox, oy, new_radius
            changed = True
        starts = C.ZONE_STAGES[self.index][0] * self.scale
        progress = max(0, min(1, (elapsed - starts) / (self.ends - starts)))
        self.current = tuple(a + (b - a) * progress for a, b in zip(self.origin, self.target))
        return changed

    def contains(self, x, y):
        zx, zy, radius = self.current
        return math.hypot(x - zx, y - zy) <= radius

    def packed(self, target=False):
        return [round(value) for value in (self.target if target else self.current)]
