"""One movement tick. The server and the client prediction both run this code."""
from shared import config as C
from shared.geometry import move, move_by
from shared.models import DOWN, LEFT, RIGHT, UP


def moving(keys):
    return bool(keys & UP) != bool(keys & DOWN) or bool(keys & LEFT) != bool(keys & RIGHT)


def advance_body(body, keys, dash_requested, speed, boosted, dt):
    """Move `body` (x, y, stamina, dash_left, push_x, push_y, push_left) by one tick of `dt` s."""
    if dash_requested and moving(keys) and body.dash_left <= 0 and body.stamina >= C.DASH_COST:
        body.dash_left = C.DASH_DURATION
        body.stamina -= C.DASH_COST
    speed *= C.BOOST_MULTIPLIER if boosted else 1
    sprint = min(dt, body.dash_left)
    if sprint == 0:
        body.stamina = min(C.MAX_STAMINA, body.stamina + C.DASH_REGEN * dt)
    distance = speed * (dt + (C.DASH_MULTIPLIER - 1) * sprint)
    body.x, body.y = move(body.x, body.y, keys, distance)
    body.dash_left = max(0, round(body.dash_left - dt, 6))
    if body.push_left > 0:  # knocked back by another player's dash
        shove = min(dt, body.push_left)
        body.x, body.y = move_by(body.x, body.y, body.push_x * shove, body.push_y * shove)
        body.push_left = max(0, round(body.push_left - dt, 6))
