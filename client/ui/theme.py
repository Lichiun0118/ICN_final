from dataclasses import dataclass

import pygame as pg

from shared import config as C

BG = (13, 19, 23)
PANEL = (24, 35, 39)
CARD = (30, 43, 46)
FIELD = (18, 27, 31)
LINE = (56, 75, 77)
TEXT = (235, 244, 240)
MUTED = (160, 182, 179)
MINT = (102, 232, 184)
DARK = (11, 30, 25)
RED = (246, 128, 134)
GOLD = (247, 197, 115)


@dataclass
class Hit:
    box: pg.Rect
    action: str


class View:
    def __init__(self):
        self.canvas = pg.Surface((C.VIEW_WIDTH, C.VIEW_HEIGHT)).convert()
        self.hits = []
        self.mouse = (-1, -1)
        self.fonts = {}
        name = next((name for name in ("microsoftjhenghei", "pingfangtc", "notosanscjk", "arial")
                     if pg.font.match_font(name)), None)
        self.family = name and pg.font.match_font(name)
        # A real bold face for Chinese text, where the Bahnschrift display font has no glyphs.
        self.bold_family = name and pg.font.match_font(name, bold=True)
        self.display_family = pg.font.match_font("bahnschrift") or self.family

    def begin(self, window):
        self.canvas.fill(BG)
        self.hits.clear()
        x, y, scale = self.transform(window)
        mx, my = pg.mouse.get_pos()
        self.mouse = ((mx - x) / scale, (my - y) / scale)

    def transform(self, window):
        width, height = window.get_size()
        scale = min(width / C.VIEW_WIDTH, height / C.VIEW_HEIGHT)
        return ((width - C.VIEW_WIDTH * scale) / 2, (height - C.VIEW_HEIGHT * scale) / 2, scale)

    def present(self, window):
        x, y, scale = self.transform(window)
        size = (max(1, round(C.VIEW_WIDTH * scale)), max(1, round(C.VIEW_HEIGHT * scale)))
        window.fill(BG)
        frame = self.canvas if scale == 1 else pg.transform.smoothscale(self.canvas, size)
        window.blit(frame, (round(x), round(y)))
        pg.display.flip()

    def rect(self, box, color=PANEL, radius=10, border=None):
        box = pg.Rect(box)
        pg.draw.rect(self.canvas, color, box, border_radius=radius)
        if border:
            pg.draw.rect(self.canvas, border, box, width=1, border_radius=radius)
        return box

    def label(self, value, x, y, size=22, color=TEXT, *, bold=False, align="topleft", width=None):
        family = self.display_family if bold and value.isascii() else self.family
        synthetic = bold
        if bold and not value.isascii() and self.bold_family not in (None, self.family):
            family, synthetic = self.bold_family, False
        key = family, size, synthetic
        if key not in self.fonts:
            font = pg.font.Font(family, size)
            font.set_bold(synthetic)
            self.fonts[key] = font
        font = self.fonts[key]
        if width is not None and font.size(value)[0] > width:
            while value and font.size(value + "…")[0] > width:
                value = value[:-1]
            value += "…"
        graphic = font.render(value, True, color)
        bounds = graphic.get_rect()
        setattr(bounds, align, (round(x), round(y)))
        self.canvas.blit(graphic, bounds)

    def button(self, action, title, box, *, primary=False, enabled=True):
        box = pg.Rect(box)
        hot = enabled and box.collidepoint(self.mouse)
        color = MINT if primary and enabled else CARD
        if hot:
            color = (146, 249, 208) if primary else (43, 62, 64)
        self.rect(box, color, border=None if primary and enabled else LINE)
        ink = DARK if primary and enabled else TEXT if enabled else MUTED
        self.label(title, *box.center, size=19, color=ink, bold=True, align="center")
        if enabled:
            self.hits.append(Hit(box, action))

    def field(self, action, title, value, box, active):
        rect = pg.Rect(box)
        self.label(title, rect.x, rect.y - 26, 17, MUTED)
        self.rect(rect, FIELD, border=MINT if active else LINE)
        self.label(value + ("|" if active else ""), rect.x + 15, rect.centery,
                   size=20, align="midleft", width=rect.width - 28)
        self.hits.append(Hit(rect, action))

    def action_at(self, pos, window):
        x, y, scale = self.transform(window)
        point = ((pos[0] - x) / scale, (pos[1] - y) / scale)
        return next((hit.action for hit in reversed(self.hits) if hit.box.collidepoint(point)), None)


def time_label(milliseconds):
    seconds = max(0, (int(milliseconds) + 999) // 1000)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def player_name(client, player_id):
    return next((row[1] for row in client.lobby if row[0] == player_id), f"Player {player_id}")
