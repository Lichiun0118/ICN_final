from math import hypot

from shared import config as C
from shared.models import DOWN, LEFT, RIGHT, UP


def overlaps_rect(x, y, radius, rectangle):
    rx, ry, width, height = rectangle
    closest_x = max(rx, min(x, rx + width))
    closest_y = max(ry, min(y, ry + height))
    return hypot(x - closest_x, y - closest_y) < radius


def clear(x, y, radius):
    return not any(overlaps_rect(x, y, radius, obstacle) for obstacle in C.OBSTACLES)


def move(x, y, keys, distance):
    dx = int(bool(keys & RIGHT)) - int(bool(keys & LEFT))
    dy = int(bool(keys & DOWN)) - int(bool(keys & UP))
    length = hypot(dx, dy)
    if not length:
        return x, y
    return move_by(x, y, dx * distance / length, dy * distance / length)


def move_by(x, y, dx, dy):
    """Move by (dx, dy), sliding along obstacles and the map edge."""
    distance = hypot(dx, dy)
    if not distance:
        return x, y
    # Small substeps prevent fast dashes from jumping through an obstacle.
    steps = max(1, int(distance / (C.PLAYER_RADIUS / 2)) + 1)
    dx, dy = dx / steps, dy / steps
    radius = C.PLAYER_RADIUS
    for _ in range(steps):
        nx = max(radius, min(C.MAP_WIDTH - radius, x + dx))
        ny = max(radius, min(C.MAP_HEIGHT - radius, y + dy))
        if clear(nx, y, radius):
            x = nx
        if clear(x, ny, radius):
            y = ny
    return x, y
