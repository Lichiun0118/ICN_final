from random import Random
import unittest

from client.prediction import TICK, Body, Prediction
from server.game_manager import Match, queue_input
from shared import config as C
from shared.models import DOWN, LEFT, Player, RIGHT, UP
from shared.movement import advance_body


class PredictionTests(unittest.TestCase):
    def test_matches_server_movement_including_walls_and_dash(self):
        rules = C.Rules()
        player = Player(1, "A", 0, "a" * 24, ("127.0.0.1", 1), 0)
        other = Player(2, "B", 1, "b" * 24, ("127.0.0.1", 2), 0)
        match = Match([player, other], rules, Random(5))
        match.items.active.clear()
        match.items.next_spawn = float("inf")  # no speed boosts in this comparison
        prediction = Prediction(rules.speed, 0)
        prediction.reconcile(player.x, player.y, player.stamina, False, 0)
        plan = [RIGHT] * 30 + [UP | LEFT] * 25 + [DOWN] * 40 + [LEFT] * 30
        dash_seq, lowest = 0, C.MAX_STAMINA
        for seq, keys in enumerate(plan, 1):
            if seq in (10, 60):
                dash_seq += 1
            queue_input(player, seq, keys, dash_seq)
            match.advance(seq * TICK)
            prediction.step(seq, keys, dash_seq)
            self.assertAlmostEqual(prediction.body.x, player.x, places=6)
            self.assertAlmostEqual(prediction.body.y, player.y, places=6)
            lowest = min(lowest, player.stamina)
        self.assertLess(lowest, C.MAX_STAMINA - C.DASH_COST / 2)  # the dashes happened

    def test_replays_unacknowledged_inputs_and_smooths_correction(self):
        prediction = Prediction(200, 0)
        prediction.reconcile(100, 100, C.MAX_STAMINA, False, 0)
        for seq in range(1, 6):
            prediction.step(seq, RIGHT, 0)
        self.assertAlmostEqual(prediction.body.x, 150)
        # The server applied inputs 1-2 but was 4 px off. Inputs 3-5 are replayed on top.
        prediction.reconcile(116, 100, C.MAX_STAMINA, False, 2)
        self.assertEqual([step.seq for step in prediction.history], [3, 4, 5])
        self.assertAlmostEqual(prediction.body.x, 146)
        drawn = prediction.position(10.0, 1.0)
        self.assertAlmostEqual(drawn[0], 150)  # no visible jump at the moment of correction
        later = prediction.position(10.0 + C.PREDICTION_SMOOTHING * 5, 1.0)
        self.assertAlmostEqual(later[0], 146, places=1)

    def test_large_correction_snaps(self):
        prediction = Prediction(200, 0)
        prediction.reconcile(100, 100, C.MAX_STAMINA, False, 0)
        prediction.step(1, RIGHT, 0)
        prediction.reconcile(400, 300, C.MAX_STAMINA, False, 1)
        self.assertEqual(prediction.position(0, 1.0), (400, 300))

    def test_shared_step_is_what_the_server_runs(self):
        body = Body(500, 350, C.MAX_STAMINA)
        advance_body(body, RIGHT, True, 200, False, TICK)
        self.assertEqual(body.stamina, C.MAX_STAMINA - C.DASH_COST)
        self.assertAlmostEqual(body.x, 500 + 200 * TICK * C.DASH_MULTIPLIER)


if __name__ == "__main__":
    unittest.main()
