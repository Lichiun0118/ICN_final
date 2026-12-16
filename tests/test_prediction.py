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

    def run_arrivals(self, arrivals):
        """Feed batches of INPUTs per server tick; return the steps applied each tick."""
        player = Player(1, "A", 0, "a" * 24, ("127.0.0.1", 1), 0)
        other = Player(2, "B", 1, "b" * 24, ("127.0.0.1", 2), 0)
        match = Match([player, other], C.Rules(), Random(5))
        seq, applied = 0, []
        for tick, count in enumerate(arrivals, 1):
            for _ in range(count):
                seq += 1
                queue_input(player, seq, 0, 0)  # stand still: running right leaves the zone
            before = player.applied_seq
            match.advance(tick * TICK)
            applied.append(player.applied_seq - before)
        return player, applied

    def test_steady_inputs_get_no_extra_delay(self):
        player, applied = self.run_arrivals([1] * 300)
        self.assertEqual(applied, [1] * 300)
        self.assertEqual(player.input_reserve, 0)

    def test_jittery_inputs_keep_a_spare_step_instead_of_stuttering(self):
        # A client sending near the tick boundary: some ticks get nothing, the next two.
        rng = Random(3)
        arrivals = [1] * 20
        while len(arrivals) < 600:
            arrivals += [0, 2] if rng.random() < 0.15 else [1]
        player, applied = self.run_arrivals(arrivals)
        first_miss = applied.index(0)
        # One stall when the buffer kicks in, then exactly one step every tick.
        self.assertEqual(applied[first_miss + 1:], [1] * (len(applied) - first_miss - 1))
        self.assertEqual(player.input_reserve, 1)
        # Once the client is steady again, the spare step is dropped after the decay window.
        player, applied = self.run_arrivals(arrivals[:60] + [1] * (C.INPUT_RESERVE_DECAY + 50))
        self.assertEqual(player.input_reserve, 0)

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

    def test_knockback_is_replayed_exactly_by_both_players(self):
        rules = C.Rules()
        dasher = Player(1, "A", 0, "a" * 24, ("127.0.0.1", 1), 0)
        target = Player(2, "B", 1, "b" * 24, ("127.0.0.1", 2), 0)
        match = Match([dasher, target], rules, Random(5))
        match.items.active.clear()
        match.items.next_spawn = float("inf")
        dasher.x, dasher.y, target.x, target.y = 380, 420, 460, 420
        lag = 3  # ticks between the server applying an input and the client hearing of it
        players = (dasher, target)
        predictions = [Prediction(rules.speed, 0) for _ in players]
        for player, prediction in zip(players, predictions):
            prediction.reconcile(player.x, player.y, player.stamina, False, 0)
        states, server_at, hit_tick = {}, {}, None
        for tick in range(1, 60):
            dash_seq = 1 if tick >= 3 else 0
            plans = ((RIGHT if tick < 12 else 0, dash_seq), (0, 0))
            for player, prediction, (keys, dash) in zip(players, predictions, plans):
                queue_input(player, tick, keys, dash)
                prediction.step(tick, keys, dash)
            match.advance(tick * TICK)
            if hit_tick is None and target.push_left > 0:
                hit_tick = tick
            states[tick] = [(p.x, p.y, p.stamina, round(p.dash_left * 1000) / 1000,
                             (p.push_x, p.push_y, round(p.push_left * 1000) / 1000)) for p in players]
            for index, p in enumerate(players):
                server_at[index, tick] = p.x, p.y
            heard = tick - lag
            if heard < 1:
                continue
            for index, prediction in enumerate(predictions):
                x, y, stamina, dash_left, push = states[heard][index]
                prediction.reconcile(x, y, stamina, False, heard, dash_left, push)
                if hit_tick is not None and heard >= hit_tick:
                    # Everything up to the hit is known: replayed ticks match the server exactly.
                    for step in prediction.history:
                        self.assertAlmostEqual(step.body.x, server_at[index, step.seq][0], places=6)
                        self.assertAlmostEqual(step.body.y, server_at[index, step.seq][1], places=6)
        self.assertIsNotNone(hit_tick)
        self.assertEqual(dasher.dash_left, 0)
        self.assertAlmostEqual(target.x - 460, C.KNOCK_SPEED * C.KNOCK_DURATION, delta=1)
        self.assertLess(dasher.x, target.x - 2 * C.PLAYER_RADIUS)

    def test_shared_step_is_what_the_server_runs(self):
        body = Body(500, 350, C.MAX_STAMINA)
        advance_body(body, RIGHT, True, 200, False, TICK)
        self.assertEqual(body.stamina, C.MAX_STAMINA - C.DASH_COST)
        self.assertAlmostEqual(body.x, 500 + 200 * TICK * C.DASH_MULTIPLIER)


if __name__ == "__main__":
    unittest.main()
