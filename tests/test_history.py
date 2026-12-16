from types import SimpleNamespace
import unittest

from network.history import LOSS_WINDOW, SPAN, STEP, NetworkHistory
from network.statistics import SnapshotStats


class HistoryTests(unittest.TestCase):
    def client(self, snapshots, rtt=40.0, delay=0.08):
        return SimpleNamespace(stats=SimpleNamespace(snapshots=snapshots),
                               latency=SimpleNamespace(current=rtt),
                               interpolation=SimpleNamespace(delay=delay))

    def test_loss_is_recent_not_since_the_match_began(self):
        history, snapshots = NetworkHistory(), SnapshotStats()
        client = self.client(snapshots)
        frame, now = 0, 0.0
        for second in range(20):
            for _ in range(20):  # 20 Hz snapshots; every 5th is lost after 10 s
                frame += 1
                if second < 10 or frame % 5:
                    snapshots.observe(frame)
                now += 0.05
                history.sample(now, client, True)
        recent = history.series(2, now)[-1][1]
        self.assertAlmostEqual(recent, 20, delta=3)
        self.assertLess(snapshots.loss, 12)  # the match-long figure hides the change

    def test_window_samples_and_gaps(self):
        history, snapshots = NetworkHistory(), SnapshotStats()
        client = self.client(snapshots)
        now = 0.0
        for _ in range(round(2 * SPAN / 0.01)):
            now += 0.01
            history.sample(now, client, playing=now > SPAN * 1.5)
        rtt = history.series(1, now)
        self.assertIn(len(rtt), (round(SPAN / STEP), round(SPAN / STEP) + 1))  # float edge
        self.assertTrue(all(0 <= ago <= SPAN for ago, _ in rtt))
        interp = history.series(3, now)
        self.assertTrue(0 < len(interp) < len(rtt))  # not playing yet: no interpolation sample
        self.assertAlmostEqual(interp[-1][1], 80)
        self.assertEqual(history.series(2, now), [])  # no snapshots seen: loss unknown
        self.assertGreater(LOSS_WINDOW, STEP)


if __name__ == "__main__":
    unittest.main()
