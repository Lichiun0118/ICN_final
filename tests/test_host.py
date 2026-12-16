from importlib.util import find_spec
import ipaddress
import socket
import time
import unittest

from client.game_client import GameClient
from client.host import HostedServer, lan_address
from tests.support import loopback_available


class HostedServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not loopback_available():
            raise unittest.SkipTest("Windows execution environment cannot receive even self-sent UDP loopback.")

    def until(self, clients, condition, limit=4):
        deadline = time.perf_counter() + limit
        while time.perf_counter() < deadline:
            for client in clients:
                client.update(time.perf_counter())
            if condition():
                return
            time.sleep(0.005)
        self.fail("timed out waiting for the hosted server")

    def test_room_runs_on_background_thread_and_shuts_down(self):
        hosted = HostedServer(0, host="127.0.0.1")
        self.addCleanup(hosted.stop)
        self.assertTrue(hosted.running)
        clients = [GameClient("127.0.0.1", hosted.port, name) for name in ("Host", "Friend")]
        for client in clients:
            self.addCleanup(client.close)
            client.connect(time.perf_counter())
        self.until(clients, lambda: all(len(c.lobby) == 2 for c in clients))
        self.assertEqual(clients[0].host, clients[0].id)

        hosted.stop()
        self.assertFalse(hosted.running)
        self.until(clients, lambda: all(c.status == "shutdown" for c in clients))
        # The port is free again once the room closes.
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(probe.close)
        probe.bind(("127.0.0.1", hosted.port))

    def test_port_in_use_raises(self):
        hosted = HostedServer(0, host="127.0.0.1")
        self.addCleanup(hosted.stop)
        with self.assertRaises(OSError):
            HostedServer(hosted.port, host="127.0.0.1")

    def test_lan_address_is_ipv4(self):
        ipaddress.IPv4Address(lan_address())


@unittest.skipUnless(find_spec("pygame"), "Pygame is unavailable in this Python environment.")
class SelfTestTest(unittest.TestCase):
    def test_self_test_hosts_joins_and_chats(self):
        if not loopback_available():
            self.skipTest("UDP loopback is unavailable.")
        import os
        from unittest.mock import patch
        from client import selftest
        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"}):
            keys = ("LOCALAPPDATA", "LASTZONE_SETTINGS")
            before = [os.environ.get(key) for key in keys]
            self.assertEqual(selftest.run(), 0)
            # The user's own settings and session paths are back afterwards.
            self.assertEqual([os.environ.get(key) for key in keys], before)


if __name__ == "__main__":
    unittest.main()
