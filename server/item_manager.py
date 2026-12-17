from itertools import count
from math import hypot

from shared import config as C
from shared.geometry import clear
from shared.models import Item


class Items:
    def __init__(self, rng):
        self.rng = rng
        self.ids = count(1)
        self.active = []
        self.next_spawn = 0.0

    def spawn(self, zone):
        cx, cy, radius = zone.current
        for attempt in range(64):
            if attempt < 48:
                x = self.rng.randint(round(cx - radius), round(cx + radius))
                y = self.rng.randint(round(cy - radius), round(cy + radius))
                if not zone.contains(x, y):
                    continue
            else:
                x = self.rng.randint(C.ITEM_RADIUS, C.MAP_WIDTH - C.ITEM_RADIUS)
                y = self.rng.randint(C.ITEM_RADIUS, C.MAP_HEIGHT - C.ITEM_RADIUS)
            if clear(x, y, C.ITEM_RADIUS) and all(
                hypot(x - item.x, y - item.y) >= C.ITEM_RADIUS * 2 for item in self.active
            ):
                kind = self.rng.choices(range(4), weights=C.ITEM_WEIGHTS, k=1)[0]
                self.active.append(Item(next(self.ids), kind, x, y))
                return

    def update(self, elapsed, players, zone):
        if elapsed >= self.next_spawn:
            self.next_spawn = elapsed + C.ITEM_INTERVAL
            if len(self.active) < C.ITEM_LIMIT:
                self.spawn(zone)
        for item in self.active[:]:
            for player in players:
                if not player.alive or not player.connected:
                    continue
                if hypot(item.x - player.x, item.y - player.y) > C.ITEM_RADIUS + C.PLAYER_RADIUS:
                    continue
                if item.kind == 0:
                    if player.hp >= C.MAX_HP:
                        continue
                    player.hp = min(C.MAX_HP, player.hp + C.HEAL_AMOUNT)
                elif item.kind == 1:
                    player.boost_left = C.BOOST_DURATION
                elif item.kind == 2:
                    player.reflect_left = C.REFLECT_DURATION
                else:
                    for other in players:
                        if other is not player and other.alive:
                            other.lag_left = C.LAG_DURATION
                self.active.remove(item)
                break
