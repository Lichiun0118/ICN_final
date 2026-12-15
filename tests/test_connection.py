import time
import unittest

from client.game_client import GameClient
from server.session import GameServer
from shared.protocol import PLAYING, RESULTS
from tests.support import loopback_available


class SocketConnectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not loopback_available():
            raise unittest.SkipTest("Windows execution environment cannot receive even self-sent UDP loopback.")

    def run_match(self, count):
        from shared import config as C

        server = GameServer("127.0.0.1", 0, C.Rules(duration=5), seed=11)
        self.addCleanup(server.close)
        clients = [GameClient(*server.address, f"Player{i}") for i in range(count)]
        now = time.perf_counter()
        for client in clients:
            self.addCleanup(client.close)
            client.connect(now)

        def until(condition, limit=4):
            nonlocal now
            for _ in range(int(limit / 0.02)):
                now += 0.02
                server.step(now)
                for client in clients:
                    client.update(now)
                if condition():
                    return
                time.sleep(0.002)
            self.fail(f"UDP flow timed out with {count} clients")

        until(lambda: all(len(c.lobby) == count for c in clients))
        self.assertEqual(len({client.id for client in clients}), count)
        for c in clients:
            c.ready(True, now)
        host = next(c for c in clients if c.id == c.host)
        until(lambda: all(all(p[3] for p in c.lobby) for c in clients))
        host.control("START_REQUEST", now, epoch=host.epoch)
        until(lambda: all(c.phase == PLAYING and c.state for c in clients))
        until(lambda: all(c.phase == RESULTS and c.result for c in clients), 6)
        self.assertTrue(all(c.result["ranks"] == host.result["ranks"] for c in clients))

    def test_two_udp_clients(self):
        self.run_match(2)

    def test_four_udp_clients(self):
        self.run_match(4)

    def test_eight_udp_clients(self):
        self.run_match(8)
