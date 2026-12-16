from dataclasses import dataclass
from pathlib import Path
import sys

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


QUALITIES = ("low", "medium", "high")
# jf open huninn (SIL OFL 1.1), shipped with the game so every computer shows the same text.
# A packaged .exe unpacks its data under sys._MEIPASS.
ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2])) / "assets"
GAME_FONT = ASSETS / "fonts" / "jf-openhuninn-2.1.ttf"


def render_scale(quality, window):
    """Canvas pixels per layout pixel. High quality draws at the window's own resolution."""
    if quality != "high":
        return 1.0
    width, height = window.get_size()
    scale = min(width / C.VIEW_WIDTH, height / C.VIEW_HEIGHT)
    return max(1.0, min(2.0, scale))  # exactly the window's scale, so nothing is resampled


class Pen:
    """Draws in layout coordinates on a surface that may be scaled up by k."""

    def __init__(self, surface, k=1.0, antialias=False):
        self.surface, self.k, self.antialias = surface, k, antialias

    def p(self, point):
        return round(point[0] * self.k), round(point[1] * self.k)

    def n(self, value):
        return max(1, round(value * self.k)) if value else 0

    def box(self, box):
        x, y, width, height = (box.x, box.y, box.w, box.h) if isinstance(box, pg.Rect) else box
        left, top = self.p((x, y))
        right, bottom = self.p((x + width, y + height))
        return pg.Rect(left, top, right - left, bottom - top)

    def line(self, color, start, end, width=1):
        pg.draw.line(self.surface, color, self.p(start), self.p(end), self.n(width))

    def lines(self, color, closed, points, width=1):
        pg.draw.lines(self.surface, color, closed, [self.p(point) for point in points], self.n(width))

    def circle(self, color, center, radius, width=0):
        draw = pg.draw.aacircle if self.antialias and hasattr(pg.draw, "aacircle") else pg.draw.circle
        draw(self.surface, color, self.p(center), max(1, round(radius * self.k)), self.n(width))

    def rect(self, color, box, width=0, radius=0):
        pg.draw.rect(self.surface, color, self.box(box), self.n(width), border_radius=self.n(radius))


class View(Pen):
    def __init__(self):
        super().__init__(None)
        self.hits = []
        self.mouse = (-1, -1)
        self.fonts = {}
        self.smooth = True
        self.resize(1.0)
        if GAME_FONT.is_file():
            # One rounded face for everything. It has a single weight and is already sturdy,
            # so headings stand out by size instead of a smeared synthetic bold.
            self.family = self.bold_family = self.display_family = str(GAME_FONT)
            self.synthetic_bold = False
            return
        self.synthetic_bold = True
        name = next((name for name in ("microsoftjhenghei", "pingfangtc", "notosanscjk", "arial")
                     if pg.font.match_font(name)), None)
        self.family = name and pg.font.match_font(name)
        # A real bold face for Chinese text, where the Bahnschrift display font has no glyphs.
        self.bold_family = name and pg.font.match_font(name, bold=True)
        self.display_family = pg.font.match_font("bahnschrift") or self.family

    def resize(self, k):
        self.k = k
        size = (round(C.VIEW_WIDTH * k), round(C.VIEW_HEIGHT * k))
        if self.surface is None or self.surface.get_size() != size:
            self.surface = pg.Surface(size).convert()

    @property
    def canvas(self):
        return self.surface

    def begin(self, window, quality="medium"):
        self.resize(render_scale(quality, window))
        self.smooth = quality != "low"
        self.antialias = quality != "low"
        self.surface.fill(BG)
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
        frame = self.surface
        if frame.get_size() != size:
            frame = (pg.transform.smoothscale if self.smooth else pg.transform.scale)(frame, size)
        window.blit(frame, (round(x), round(y)))
        pg.display.flip()

    def rect(self, box, color=PANEL, radius=10, border=None):
        box = pg.Rect(box)
        pg.draw.rect(self.surface, color, self.box(box), border_radius=self.n(radius))
        if border:
            pg.draw.rect(self.surface, border, self.box(box), width=self.n(1),
                         border_radius=self.n(radius))
        return box

    def font(self, family, size, bold):
        key = family, size, bold
        if key not in self.fonts:
            font = pg.font.Font(family, size)
            font.set_bold(bold)
            self.fonts[key] = font
        return self.fonts[key]

    def label_font(self, value, size, bold):
        family = self.display_family if bold and value.isascii() else self.family
        synthetic = bold and self.synthetic_bold
        if bold and not value.isascii() and self.bold_family not in (None, self.family):
            family, synthetic = self.bold_family, False
        return self.font(family, max(1, round(size * self.k)), synthetic)

    def text_width(self, value, size=22, bold=False):
        """Width of a label in layout units."""
        return self.label_font(value, size, bold).size(value)[0] / self.k

    def label(self, value, x, y, size=22, color=TEXT, *, bold=False, align="topleft", width=None):
        font = self.label_font(value, size, bold)
        if width is not None and font.size(value)[0] > width * self.k:
            while value and font.size(value + "…")[0] > width * self.k:
                value = value[:-1]
            value += "…"
        graphic = font.render(value, True, color)
        bounds = graphic.get_rect()
        setattr(bounds, align, self.p((x, y)))
        self.surface.blit(graphic, bounds)
        return bounds.width / self.k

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
