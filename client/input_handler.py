"""Translate the current keyboard state into a UDP input bit mask."""
import pygame as pg

from shared.models import DOWN, LEFT, RIGHT, SHIFT, UP


def movement():
    if not pg.key.get_focused():
        return 0
    pressed = pg.key.get_pressed()
    keys = ((pg.K_w, UP), (pg.K_s, DOWN), (pg.K_a, LEFT), (pg.K_d, RIGHT),
            (pg.K_LSHIFT, SHIFT), (pg.K_RSHIFT, SHIFT))
    mask = 0
    for key, flag in keys:
        if pressed[key]:
            mask |= flag
    return mask
