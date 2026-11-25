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
    input_at: float = 0
    dash_seq: int = 0
    dash_requested: bool = False
    dash_left: float = 0
    boost_left: float = 0

    @property
    def connected(self):
        return self.disconnected is None


@dataclass(frozen=True)
class Item:
    id: int
    kind: int
    x: int
    y: int
