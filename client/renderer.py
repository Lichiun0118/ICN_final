from client.i18n import tr
import pygame as pg

from client.ui import hud, lobby, main_menu, result_screen
from client.ui.theme import GOLD, LINE, MINT, MUTED, RED, TEXT, View, player_name
from shared import config as C


class Renderer:
    def __init__(self):
        self.view = View()
        size = (C.MAP_WIDTH, C.MAP_HEIGHT)
        self.ground = pg.Surface(size).convert()
        self.arena = pg.Surface(size).convert()
        self.danger = pg.Surface(size, pg.SRCALPHA)
        self.name_font = pg.font.Font(self.view.family, 15)
        self.make_ground()

    def make_ground(self):
        self.ground.fill((33, 53, 52))
        width, height = self.ground.get_size()
        for x in range(0, width, 40):
            pg.draw.line(self.ground, (42, 64, 62), (x, 0), (x, height))
        for y in range(0, height, 40):
            pg.draw.line(self.ground, (42, 64, 62), (0, y), (width, y))
        for obstacle in C.OBSTACLES:
            rect = pg.Rect(obstacle)
            pg.draw.rect(self.ground, (18, 31, 33), rect.move(3, 5), border_radius=5)
            pg.draw.rect(self.ground, (66, 82, 81), rect, border_radius=5)
            pg.draw.rect(self.ground, (105, 121, 114), rect, width=2, border_radius=5)
            pg.draw.line(self.ground, (96, 114, 108),
                         (rect.left + 10, rect.top + 8), (rect.right - 10, rect.top + 8))

    def match(self, app, now):
        c = app.client
        state = c.interpolation.sample(now)
        v = self.view
        if state is None:
            v.label(tr("Synchronizing with the server…"), 660, 389, 29, MUTED, align="center")
            v.button("disconnect", tr("Disconnect"), (555, 459, 210, 51))
            return
        self.arena.blit(self.ground, (0, 0))
        cx, cy, radius = (round(value) for value in state["zone"])
        self.danger.fill((144, 31, 44, 106))
        pg.draw.circle(self.danger, (0, 0, 0, 0), (cx, cy), radius)
        self.arena.blit(self.danger, (0, 0))
        pg.draw.circle(self.arena, (179, 255, 211), (cx, cy), radius, 3)
        _, _, current = state["zone"]
        if current >= 45:
            pg.draw.line(self.arena, (139, 164, 149), (cx - 5, cy), (cx + 5, cy), 1)
            pg.draw.line(self.arena, (139, 164, 149), (cx, cy - 5), (cx, cy + 5), 1)

        latest = c.state or state
        for _, kind, x, y in latest["i"]:
            ink = MINT if kind == 0 else GOLD
            pg.draw.circle(self.arena, (18, 35, 35), (x, y), C.ITEM_RADIUS + 2)
            pg.draw.circle(self.arena, ink, (x, y), C.ITEM_RADIUS, 2)
            if kind == 0:
                pg.draw.line(self.arena, ink, (x - 5, y), (x + 5, y), 2)
                pg.draw.line(self.arena, ink, (x, y - 5), (x, y + 5), 2)
            else:
                pg.draw.lines(self.arena, ink, False, [(x - 5, y + 3), (x, y - 3),
                                                       (x + 5, y + 3)], 2)
        colors = {p[0]: C.COLORS[p[2]] for p in c.lobby}
        current_players = {p[0]: p for p in latest["p"]}
        predicted = c.predicted_position(now)
        for pid, x, y, hp, _, flags in state["p"]:
            _, _, _, hp, _, flags = current_players.get(pid, [pid, x, y, hp, 0, flags])
            if not flags & 1:
                continue
            if pid == c.id and predicted is not None:
                x, y = predicted
            x, y = round(x), round(y)
            ink = colors.get(pid, TEXT) if flags & 2 else MUTED
            radius = C.PLAYER_RADIUS
            pg.draw.circle(self.arena, (13, 27, 26), (x + 1, y + 2), radius + 4)
            pg.draw.circle(self.arena, ink, (x, y), radius)
            if pid in (c.id, app.spectating) or flags & 4:
                highlight = GOLD if flags & 4 or pid == app.spectating else TEXT
                pg.draw.circle(self.arena, highlight, (x, y), radius + 4, 2)
            name = self.name_font.render(player_name(c, pid), True, TEXT)
            label_x = max(2, min(self.arena.get_width() - name.get_width() - 2,
                                 x - name.get_width() // 2))
            label_y = y - 38 if y >= 39 else y + 27
            bounds = name.get_rect(topleft=(label_x, label_y))
            pg.draw.rect(self.arena, (20, 30, 31), bounds.inflate(7, 1), border_radius=4)
            self.arena.blit(name, bounds)
            pg.draw.rect(self.arena, (21, 32, 33), (x - 16, y + 18, 33, 5), border_radius=2)
            fraction = hp / C.MAX_HP
            pg.draw.rect(self.arena, RED if fraction < 0.3 else MINT,
                         (x - 15, y + 19, max(1, round(31 * fraction)), 3), border_radius=1)
        map_view = self.arena
        if map_view.get_size() != (1000, 700):
            map_view = pg.transform.smoothscale(map_view, (1000, 700))
        v.canvas.blit(map_view, (25, 75))
        pg.draw.rect(v.canvas, LINE, (24, 74, 1002, 702), 1)
        hud.draw(v, app, latest, now)

    def connection_lost(self, app):
        v = self.view
        v.label(tr("Connection Interrupted"), 74, 129, 57, bold=True)
        v.label(tr(app.message), 78, 239, 22, RED, width=1160)
        if app.client and app.client.token and app.client.status not in ("shutdown", "connecting"):
            v.button("resume", tr("Reconnect"), (77, 325, 245, 54), primary=True)
        v.button("menu", tr("Main Menu"), (77, 398, 245, 54))

    def draw(self, app, now):
        v = self.view
        v.begin(app.window)
        page = app.page
        if page == "lobby":
            lobby.draw(v, app, now)
        elif page == "match":
            self.match(app, now)
        elif page == "results":
            result_screen.draw(v, app)
        elif page == "lost":
            self.connection_lost(app)
        else:
            main_menu.draw(v, app)
        if app.client and app.client.leaving:
            v.rect((529, 349, 262, 82), border=LINE)
            v.label(tr("Disconnecting…"), 660, 389, 24, MINT, align="center")
            v.hits.clear()
        v.present(app.window)
