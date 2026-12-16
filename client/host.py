"""Run the authoritative server inside the game so one player can host a room."""
import select
import socket
import threading
import time

from server.session import GameServer
from shared import config as C


def lan_address():
    """Best guess at this computer's LAN IPv4 address, for friends to type in."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # connect() on UDP only picks a route; no datagram is sent.
        probe.connect(("192.0.2.1", 9))
        return probe.getsockname()[0]
    except OSError:
        return C.LOCAL_HOST
    finally:
        probe.close()


class HostedServer:
    """A GameServer stepped on a background thread.

    The host's own client still talks to it over real UDP on 127.0.0.1, so the host
    plays under the same authoritative rules, prediction and reconciliation as everyone.
    """

    def __init__(self, port, rules=None, host=C.HOST, seed=None):
        self.server = GameServer(host, port, rules, seed)  # OSError if the port is taken
        self.port = self.server.address[1]
        self.address = lan_address()
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.run, name="lastzone-host", daemon=True)
        self.thread.start()

    def run(self):
        try:
            while not self.stopping.is_set():
                select.select([self.server.socket], [], [], 0.005)
                self.server.step(time.perf_counter())
        except OSError:
            pass
        finally:
            # Closing on this thread sends SHUTDOWN to everyone still in the room.
            self.server.close()

    @property
    def running(self):
        return self.thread.is_alive()

    def stop(self, timeout=1.0):
        self.stopping.set()
        self.thread.join(timeout)
