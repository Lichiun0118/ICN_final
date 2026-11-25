"""Deterministic test transport. The production client always uses OS UDP sockets."""
from collections import defaultdict, deque
import socket


class DatagramPipe:
    def __init__(self):
        self.queues = defaultdict(deque)
        self.drop = lambda *_: False

    def endpoint(self, address):
        return PipeEndpoint(self, address)


class PipeEndpoint:
    def __init__(self, pipe, address):
        self.pipe, self.address = pipe, address

    def sendto(self, data, target):
        if not self.pipe.drop(data, self.address, target):
            self.pipe.queues[target].append((data, self.address))
        return len(data)

    def recvfrom(self, size):
        queue = self.pipe.queues[self.address]
        if not queue:
            raise BlockingIOError
        data, source = queue.popleft()
        return data[:size], source

    def close(self):
        self.pipe.queues.pop(self.address, None)


def loopback_available():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        probe.settimeout(0.5)
        try:
            probe.sendto(b"last-zone", probe.getsockname())
            return probe.recvfrom(64)[0] == b"last-zone"
        except (TimeoutError, PermissionError):
            return False
