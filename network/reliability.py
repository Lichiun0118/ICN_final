"""Selective application-layer reliability for control datagrams."""
from dataclasses import dataclass
from secrets import token_hex

from shared import config as C
from shared.protocol import packet


def event_id():
    return token_hex(12)


@dataclass
class Pending:
    message: dict
    due: float
    expires: float


class Reliability:
    def __init__(self):
        self.pending = {}
        self.seen = {}
        self.retries = 0
        self.expired = 0

    def queue(self, kind, now, sign=None, **fields):
        key = event_id()
        message = packet(kind, eid=key, **fields)
        if sign is not None:
            message["mac"] = sign(message)
        self.pending[key] = Pending(message, now, now + C.RELIABLE_TIMEOUT)
        return key

    def acknowledge(self, key):
        return self.pending.pop(key, None) is not None

    def first(self, key, now):
        if key in self.seen:
            return False
        self.seen[key] = now + C.RELIABLE_TIMEOUT * 3
        return True

    def pump(self, now, send):
        for key, pending in list(self.pending.items()):
            if now >= pending.expires:
                del self.pending[key]
                self.expired += 1
            elif now >= pending.due:
                if pending.due > pending.expires - C.RELIABLE_TIMEOUT:
                    self.retries += 1
                send(pending.message)
                pending.due = now + C.RETRY_INTERVAL
        for key, expires in list(self.seen.items()):
            if now >= expires:
                del self.seen[key]
