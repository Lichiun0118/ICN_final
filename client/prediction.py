"""Client-side prediction for the local player.

Each local tick sends one INPUT and immediately moves the local player with the same
movement code the server runs. A STATE echoes the newest INPUT `seq` the server applied
to each player. The client restarts from that authoritative position, replays the inputs
the server has not applied yet, and fades the visual difference out instead of jumping.
"""
from collections import deque
from dataclasses import dataclass, replace
from math import exp, hypot

from shared import config as C
from shared.movement import advance_body

TICK = 1 / C.TICK_RATE


@dataclass
class Body:
    x: float
    y: float
    stamina: float
    dash_left: float = 0
    push_x: int = 0
    push_y: int = 0
    push_left: float = 0


@dataclass
class Step:
    seq: int
    keys: int
    dash: bool
    body: Body | None  # predicted state after this tick


class Prediction:
    def __init__(self, speed, dash_seq):
        self.speed = speed
        self.body = None
        self.previous = None
        self.boosted = False
        self.history = deque(maxlen=C.TICK_RATE * 5)
        self.error = (0.0, 0.0)
        self.smoothed_at = None
        self.corrections = deque(maxlen=50)
        self.last_dash = dash_seq

    def step(self, seq, keys, dash_seq):
        dash = dash_seq > self.last_dash
        self.last_dash = dash_seq
        if self.body is not None:
            self.previous = self.body.x, self.body.y
            advance_body(self.body, keys, dash, self.speed, self.boosted, TICK)
        self.history.append(Step(seq, keys, dash, None if self.body is None else replace(self.body)))

    def reconcile(self, x, y, stamina, boosted, ack, dash_left=0.0, push=(0, 0, 0.0)):
        """Restart from the server's state after INPUT `ack` and replay newer inputs.

        The server also sends the dash timer and any knockback in progress, so a dash cut
        short by a hit, or a push from another player, replays exactly as the server runs it.
        """
        self.boosted = boosted
        while self.history and self.history[0].seq <= ack:
            self.history.popleft()
        body = Body(x, y, stamina, dash_left, *push)
        for step in self.history:
            advance_body(body, step.keys, step.dash, self.speed, boosted, TICK)
            step.body = replace(body)
        if self.body is None:
            self.body, self.previous = body, (body.x, body.y)
            return
        dx, dy = self.body.x - body.x, self.body.y - body.y
        distance = hypot(dx, dy)
        self.corrections.append(distance)
        px, py = self.previous
        if distance > C.PREDICTION_SNAP:
            self.error, self.previous = (0.0, 0.0), (body.x, body.y)
        else:
            # Keep the drawn position where it was. The offset then fades out over time.
            self.error = self.error[0] + dx, self.error[1] + dy
            self.previous = px - dx, py - dy
        self.body = body

    def position(self, now, alpha):
        """Drawn position between the last two ticks, plus the fading correction."""
        if self.body is None:
            return None
        if self.smoothed_at is not None:
            fade = exp(-max(0.0, now - self.smoothed_at) / C.PREDICTION_SMOOTHING)
            self.error = self.error[0] * fade, self.error[1] * fade
        self.smoothed_at = now
        px, py = self.previous
        return (px + (self.body.x - px) * alpha + self.error[0],
                py + (self.body.y - py) * alpha + self.error[1])

    @property
    def average_correction(self):
        return sum(self.corrections) / len(self.corrections) if self.corrections else None
