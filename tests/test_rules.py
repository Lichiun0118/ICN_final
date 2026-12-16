import math
from random import Random
import unittest

from server.game_manager import Match
from server.lobby_manager import start_error
from server.zone_manager import Zone
from shared import config as C
from shared.geometry import move
from shared.models import Player, DOWN, RIGHT, LEFT


def players():
    return [Player(i, str(i), i - 1, "", ("localhost", i), 0) for i in (1, 2)]


class RulesTests(unittest.TestCase):
    def test_normalized_motion_and_bounds(self):
        x, y = move(30, 30, RIGHT | DOWN, 10)
        self.assertAlmostEqual(math.hypot(x - 30, y - 30), 10)
        self.assertEqual(move(20, 35, LEFT, 100)[0], C.PLAYER_RADIUS)

    def test_collision_and_wall_slide(self):
        x, y = move(136, 165, RIGHT | DOWN, 20)
        self.assertLessEqual(x, 137)
        self.assertGreater(y, 165)

    def test_zone_changes_center_and_stays_inside_previous(self):
        zone = Zone(150, Random(11))
        for seconds, _, _ in C.ZONE_STAGES[1:]:
            old = zone.target
            zone.update(seconds)
            self.assertEqual(zone.current, old)
            x, y, r = zone.target
            self.assertLessEqual(r + math.hypot(x - old[0], y - old[1]), old[2] + 1e-8)
        self.assertNotEqual(zone.current[:2], (500, 350))
        self.assertEqual(zone.current[2], 40)

    def test_last_zone_closes_completely(self):
        from random import Random
        from server.zone_manager import Zone
        zone = Zone(C.MATCH_DURATION, Random(4))
        zone.update(C.ZONE_STAGES[-1][0] + 5)
        self.assertAlmostEqual(zone.current[2], C.ZONE_STAGES[-2][2] / 2, places=6)
        zone.update(C.MATCH_DURATION)
        self.assertEqual(zone.packed()[2], 0)
        cx, cy, _ = zone.current
        self.assertFalse(zone.contains(cx + 1, cy))  # nowhere is safe at the end

    def test_damage_and_reentry_and_last_survivor(self):
        a, b = players()
        match = Match([a, b], C.Rules(), Random(3))
        match.items.active.clear()
        match.items.next_spawn = 100
        a.x, a.y = 15, 15
        for _ in range(20):
            match.advance(0)
        self.assertEqual(a.hp, 90)
        a.x, a.y = 500, 350
        match.advance(0)
        self.assertEqual(a.hp, 90)
        a.x, a.y, a.hp = 15, 15, 0.5
        match.advance(0)
        self.assertFalse(a.alive)
        self.assertEqual(a.hp, 0)
        self.assertEqual(match.result["winners"], [b.id])

    def test_timeout_tiebreak_and_draw(self):
        a, b = players()
        match = Match([a, b], C.Rules(duration=1), Random(3))
        match.zone.update(1)
        cx, cy, _ = match.zone.current
        a.x, a.y, b.x, b.y = cx, cy, cx + 25, cy
        self.assertEqual(match.rank()["winners"], [a.id])
        b.hp = a.hp + 1
        self.assertEqual(match.rank()["winners"], [b.id])
        b.x, b.y, b.hp = cx, cy, a.hp
        self.assertEqual(match.rank()["winners"], [a.id, b.id])
        self.assertEqual([row[1] for row in match.rank()["ranks"]], [1, 1])

    def test_lobby_permission_and_readiness(self):
        a, b = players()
        a.ready = True
        self.assertIsNotNone(start_error([a, b], b.id))
        self.assertIsNotNone(start_error([a, b], a.id))
        b.ready = True
        self.assertIsNone(start_error([a, b], a.id))
        a.disconnected = 1
        self.assertIsNotNone(start_error([a, b], b.id))
