from math import hypot
from random import Random
import unittest

from server.game_manager import Match, queue_input
from shared import config as C
from shared.geometry import clear
from shared.models import Item, Player, RIGHT


class ItemsAndDashTests(unittest.TestCase):
    def setUp(self):
        self.p = Player(1, "Alice", 0, "", ("localhost", 123), 0)
        self.other = Player(2, "Bob", 1, "", ("localhost", 124), 0)
        self.match = Match([self.p, self.other], C.Rules(damage=0), Random(42))
        self.p.x, self.p.y = 500, 450
        self.match.items.active.clear()
        self.match.items.next_spawn = 1000

    def test_lost_inputs_are_recovered_from_redundant_history(self):
        from shared.models import LEFT, UP
        queue_input(self.p, 1, RIGHT, 0)
        # INPUT 2 (UP with a dash) and 3 (LEFT) were lost; 4 repeats them in its history.
        queue_input(self.p, 4, RIGHT, 1, [[LEFT, 1], [UP, 1], [RIGHT, 0]])
        self.assertEqual(list(self.p.steps), [(1, RIGHT, False), (2, UP, True), (3, LEFT, False),
                                              (4, RIGHT, False)])
        # Without history, a gap still repeats the newest keys (at most INPUT_GAP_FILL steps).
        queue_input(self.p, 7, UP, 1)
        self.assertEqual(list(self.p.steps)[-3:], [(5, UP, False), (6, UP, False), (7, UP, False)])

    def test_items_spawn_clear_of_obstacles_and_prefer_zone(self):
        for _ in range(C.ITEM_LIMIT):
            self.match.items.spawn(self.match.zone)
        self.assertEqual(len(self.match.items.active), C.ITEM_LIMIT)
        for i in self.match.items.active:
            self.assertTrue(clear(i.x, i.y, C.ITEM_RADIUS))
            self.assertTrue(self.match.zone.contains(i.x, i.y))

    def test_heal_is_capped_and_pickup_removes_item(self):
        self.p.hp = 90
        self.match.items.active = [Item(30, 0, 500, 450)]
        self.match.advance(0)
        self.assertEqual(self.p.hp, C.MAX_HP)
        self.assertEqual(self.match.items.active, [])

    def test_boost_refreshes_and_expires(self):
        self.match.items.active = [Item(31, 1, 500, 450)]
        self.match.advance(0)
        self.assertEqual(self.p.boost_left, C.BOOST_DURATION)
        for _ in range(30):
            self.match.advance(0)
        self.match.items.active = [Item(32, 1, 500, 450)]
        self.match.advance(0)
        self.assertEqual(self.p.boost_left, C.BOOST_DURATION)
        for _ in range(round(C.BOOST_DURATION * C.TICK_RATE)):
            self.match.advance(0)
        self.assertEqual(self.p.boost_left, 0)

    def test_dash_consumes_stamina_then_regenerates(self):
        queue_input(self.p, 1, RIGHT, 1)
        origin = self.p.x, self.p.y
        self.match.advance(1)
        self.assertAlmostEqual(hypot(self.p.x - origin[0], self.p.y - origin[1]),
                               C.MOVE_SPEED * C.DASH_MULTIPLIER / C.TICK_RATE)
        self.assertEqual(self.p.stamina, C.MAX_STAMINA - C.DASH_COST)
        for seq in range(2, 10):
            queue_input(self.p, seq, 0, 1)
            self.match.advance(2)
        self.assertGreater(self.p.stamina, C.MAX_STAMINA - C.DASH_COST)
        self.assertEqual(self.p.dash_left, 0)
