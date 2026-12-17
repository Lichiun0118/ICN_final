import pygame as pg

from client.i18n import tr
from client.ui import chat, graphs, hud, lobby, main_menu, result_screen
from client.ui.theme import GOLD, LINE, MINT, MUTED, RED, TEXT, Pen, View, player_name
from shared import config as C


class Renderer:
    def __init__(self):
        self.view = View()
        self.k = None
        self.scale_map(1.0)

    def scale_map(self, k):
        """(Re)build the map surfaces at k canvas pixels per map pixel."""
        if k == self.k:
            return
        self.k = k
        size = (round(C.MAP_WIDTH * k), round(C.MAP_HEIGHT * k))
        self.ground = pg.Surface(size).convert()
        self.arena = pg.Surface(size).convert()
        self.danger = pg.Surface(size, pg.SRCALPHA)
        self.pen = Pen(self.arena, k)
        self.name_font = pg.font.Font(self.view.family, round(15 * k))
        self.make_ground()

    def make_ground(self):
        self.ground.fill((33, 53, 52))
        pen = Pen(self.ground, self.k)
        for x in range(0, C.MAP_WIDTH, 40):
            pen.line((42, 64, 62), (x, 0), (x, C.MAP_HEIGHT))
        for y in range(0, C.MAP_HEIGHT, 40):
            pen.line((42, 64, 62), (0, y), (C.MAP_WIDTH, y))
        for obstacle in C.OBSTACLES:
            rect = pg.Rect(obstacle)
            pen.rect((18, 31, 33), rect.move(3, 5), radius=5)
            pen.rect((66, 82, 81), rect, radius=5)
            pen.rect((105, 121, 114), rect, width=2, radius=5)
            pen.line((96, 114, 108), (rect.left + 10, rect.top + 8), (rect.right - 10, rect.top + 8))

    def match(self, app, now):
        c = app.client
        state = c.interpolation.sample(now)
        v = self.view
        if state is None:
            v.label(tr("Synchronizing with the server…"), 660, 389, 29, MUTED, align="center")
            v.button("disconnect", tr("Disconnect"), (555, 459, 210, 51))
            return
        self.scale_map(v.k)
        pen = self.pen
        pen.antialias = v.antialias
        self.arena.blit(self.ground, (0, 0))
        cx, cy, radius = state["zone"]
        self.danger.fill((144, 31, 44, 106))
        Pen(self.danger, self.k).circle((0, 0, 0, 0), (cx, cy), radius)
        self.arena.blit(self.danger, (0, 0))
        pen.circle((179, 255, 211), (cx, cy), radius, 3)
        if radius >= 45:
            pen.line((139, 164, 149), (cx - 5, cy), (cx + 5, cy), 1)
            pen.line((139, 164, 149), (cx, cy - 5), (cx, cy + 5), 1)

        latest = c.state or state
        for _, kind, x, y in latest["i"]:
            ink = (MINT, GOLD, (117, 184, 255), (190, 167, 255))[kind]
            pen.circle((18, 35, 35), (x, y), C.ITEM_RADIUS + 2)
            pen.circle(ink, (x, y), C.ITEM_RADIUS, 2)
            if kind == 0:
                pen.line(ink, (x - 5, y), (x + 5, y), 2)
                pen.line(ink, (x, y - 5), (x, y + 5), 2)
            elif kind == 1:
                pen.lines(ink, False, [(x - 5, y + 3), (x, y - 3), (x + 5, y + 3)], 2)
            elif kind == 2:
                pen.circle(ink, (x, y), 4, 2)
            else:
                pen.lines(ink, False, [(x - 5, y - 2), (x - 1, y + 3), (x + 1, y - 3), (x + 5, y + 2)], 2)
        colors = {p[0]: C.COLORS[p[2]] for p in c.lobby}
        current_players = {p[0]: p for p in latest["p"]}
        predicted = c.predicted_position(now)
        for pid, x, y, hp, _, flags in state["p"]:
            _, _, _, hp, _, flags = current_players.get(pid, [pid, x, y, hp, 0, flags])
            if not flags & 1:
                continue
            if pid == c.id and predicted is not None:
                x, y = predicted
            if not v.antialias:
                x, y = round(x), round(y)  # low quality keeps whole-pixel positions
            ink = colors.get(pid, TEXT) if flags & 2 else MUTED
            radius = C.PLAYER_RADIUS
            pen.circle((13, 27, 26), (x + 1, y + 2), radius + 4)
            pen.circle(ink, (x, y), radius)
            if pid in (c.id, app.spectating) or flags & 4:
                highlight = GOLD if flags & 4 or pid == app.spectating else TEXT
                pen.circle(highlight, (x, y), radius + 4, 2)
            if flags & 8:  # knocked back by a dash
                pen.circle(RED, (x, y), radius + 8, 2)
            if flags & 16:  # network lag debuff
                pen.circle((190, 167, 255), (x, y), radius + 6, 2)
            if flags & 32:  # reflect shield
                pen.circle((117, 184, 255), (x, y), radius + 6, 2)
            name = self.name_font.render(player_name(c, pid), True, TEXT)
            k = self.k
            width = name.get_width() / k
            label_x = max(2, min(C.MAP_WIDTH - width - 2, x - width / 2))
            label_y = y - 38 if y >= 39 else y + 27
            bounds = name.get_rect(topleft=pen.p((label_x, label_y)))
            pg.draw.rect(self.arena, (20, 30, 31), bounds.inflate(pen.n(7), pen.n(1)),
                         border_radius=pen.n(4))
            self.arena.blit(name, bounds)
            pen.rect((21, 32, 33), (x - 16, y + 18, 33, 5), radius=2)
            fraction = hp / C.MAX_HP
            pen.rect(RED if fraction < 0.3 else MINT,
                     (x - 15, y + 19, max(1, round(31 * fraction)), 3), radius=1)
        v.canvas.blit(self.arena, v.p((25, 75)))
        Pen.rect(v, LINE, (24, 74, 1002, 702), 1)
        hud.draw(v, app, latest, now)
        if app.overlay:
            graphs.draw(v, app.client.history, now, (35, 85, 330, 270))
        chat.draw(v, app, now, (35, 547, 560, 220), overlay=True)

    def connection_lost(self, app):
        v = self.view
        v.label(tr("Connection Interrupted"), 74, 129, 57, bold=True)
        v.label(tr(app.message), 78, 239, 22, RED, width=1160)
        if app.client and app.client.token and app.client.status not in ("shutdown", "connecting"):
            v.button("resume", tr("Reconnect"), (77, 325, 245, 54), primary=True)
        v.button("menu", tr("Main Menu"), (77, 398, 245, 54))

    def draw(self, app, now):
        v = self.view
        v.begin(app.window, app.settings["quality"])
        page = app.page
        if page == "lobby":
            lobby.draw(v, app, now)
        elif page == "match":
            self.match(app, now)
        elif page == "results":
            result_screen.draw(v, app, now)
        elif page == "lost":
            self.connection_lost(app)
        else:
            main_menu.draw(v, app)
        if app.client and app.client.leaving:
            v.rect((529, 349, 262, 82), border=LINE)
            v.label(tr("Disconnecting…"), 660, 389, 24, MINT, align="center")
            v.hits.clear()
        v.present(app.window)
