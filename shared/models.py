from collections import deque
from dataclasses import dataclass, field

from network.reliability import Reliability
from shared import config as C

UP, DOWN, LEFT, RIGHT, SHIFT = (1, 2, 4, 8, 16)


@dataclass
class Player:
    id: int
    name: str
    color: int
    token: str
    address: tuple[str, int]
    last_seen: float
    reliable: Reliability = field(default_factory=Reliability)
    chat_tokens: float = C.CHAT_BURST
    chat_time: float = 0.0
    key: bytes = b""  # session key; client datagrams are checked with an HMAC under it
    disconnected: float | None = None
    voluntary: bool = False
    ready: bool = False
    ready_rev: int = -1
    x: float = 0
    y: float = 0
    hp: float = C.MAX_HP
    stamina: float = C.MAX_STAMINA
    alive: bool = True
    died_at: float = 0
    input_seq: int = -1
    keys: int = 0
    dash_seq: int = 0
    steps: deque = field(default_factory=deque)  # queued (seq, keys, dash)
    applied_seq: int = 0
    input_budget: float = 0
    input_reserve: int = 0  # spare queued steps kept against send-timing jitter
    input_primed: bool = False  # the queue has filled up to the reserve and is draining
    input_calm: int = 0  # ticks since the spare step was last needed
    dash_left: float = 0
    push_x: int = 0  # knockback velocity, px/s
    push_y: int = 0
    push_left: float = 0
    boost_left: float = 0
    reflect_left: float = 0
    lag_left: float = 0

    @property
    def connected(self):
        return self.disconnected is None


@dataclass(frozen=True)
class Item:
    id: int
    kind: int
    x: int
    y: int
