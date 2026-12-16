import pygame as pg

from shared import config as C
from client.ui.theme import BG, PANEL, CARD, LINE, MINT, MUTED, TEXT, RED


def backdrop(v):
    v.rect((674, 68, 598, 684), PANEL, 24, LINE)
    for x in range(696, 1260, 28):
        pg.draw.line(v.canvas, (34, 48, 51), (x, 93), (x, 725))
    for y in range(94, 740, 28):
        pg.draw.line(v.canvas, (34, 48, 51), (698, y), (1246, y))
    pg.draw.circle(v.canvas, (28, 57, 49), (971, 417), 217)
    for radius, color in ((217, MINT), (164, (69, 125, 107)), (105, (57, 102, 86))):
        pg.draw.circle(v.canvas, color, (971, 417), radius, 2)
    pg.draw.line(v.canvas, LINE, (958, 417), (983, 417), 2)
    pg.draw.line(v.canvas, LINE, (971, 404), (971, 429), 2)
    for x, y, color in ((852, 320, MINT), (1105, 479, (246, 191, 115)),
                        (1016, 352, (121, 190, 255)), (1150, 600, RED)):
        pg.draw.circle(v.canvas, BG, (x, y), 15)
        pg.draw.circle(v.canvas, color, (x, y), 10)
    v.label("SURVIVAL MAP", 701, 98, 16, MUTED, bold=True)
    v.label(f"{C.MAP_WIDTH} × {C.MAP_HEIGHT}", 1246, 718, 16, MUTED, align="topright")


def draw(v, app):
    backdrop(v)
    if app.page == "menu":
        v.label("LAST", 72, 119, 123, TEXT, bold=True)
        v.label("ZONE", 68, 221, 123, MINT, bold=True)
        v.label("Online survival arena", 79, 377, 25, MUTED)
        v.button("join", "Join Game", (77, 440, 414, 55), primary=True)
        v.button("hostgame", "Host Game", (77, 509, 414, 55))
        v.button("settings", "Settings", (77, 578, 414, 55))
        v.button("quit", "Quit Game", (77, 647, 414, 55))
        return

    v.button("menu", "‹  Main Menu", (75, 86, 161, 40))
    if app.page == "settings":
        v.label("Settings", 74, 150, 54, bold=True)
        v.label("F3 toggles network statistics during a match.", 77, 231, 19, MUTED)
        v.button("overlay", f"Debug overlay  {'ON' if app.overlay else 'OFF'}", (77, 270, 500, 46))
        v.label("Network simulation", 77, 360, 25, bold=True)
        v.button("test", f"Test mode  {'ON' if app.test_mode else 'OFF'}", (77, 409, 500, 45),
                 primary=app.test_mode)
        v.button("delay", f"One-way delay  {app.delay} ms", (77, 472, 500, 45), enabled=app.test_mode)
        v.button("loss", f"Packet loss  {app.loss}%", (77, 528, 500, 45), enabled=app.test_mode)
        v.button("reorder", f"Reordering  {'ON' if app.reorder else 'OFF'}", (77, 584, 500, 45),
                 enabled=app.test_mode)
        v.label("Click a setting to cycle its presets.", 77, 659, 17, MUTED)
    elif app.page == "hostgame":
        v.label("Host Game", 74, 150, 54, bold=True)
        starting = app.client is not None and app.client.status == "connecting"
        v.field("name", "PLAYER NAME", app.fields["name"], (77, 280, 500, 49), app.focus == "name")
        v.field("port", "UDP PORT", app.fields["port"], (77, 377, 133, 49), app.focus == "port")
        v.button("create", "Starting…" if starting else "Create Room",
                 (77, 470, 500, 54), primary=True, enabled=not starting)
        if app.message:
            v.label(app.message, 78, 548, 17, RED, width=500)
        v.label("The room runs inside this game, so no separate server is needed.", 78, 608, 17, MUTED)
        v.label("Friends on the same network join with this computer's address,", 78, 630, 17, MUTED)
        v.label("shown in the lobby. Allow Python through Windows Firewall if asked.",
                78, 652, 17, MUTED)
        v.label("Leaving the lobby closes the room for everyone.", 78, 674, 17, MUTED)
    else:
        v.label("Join Game", 74, 150, 54, bold=True)
        joining = app.client is not None and app.client.status == "connecting"
        for action, title, box in (
            ("name", "PLAYER NAME", (77, 280, 500, 49)),
            ("host", "SERVER ADDRESS", (77, 377, 350, 49)),
            ("port", "UDP PORT", (444, 377, 133, 49)),
        ):
            v.field(action, title, app.fields[action], box, app.focus == action)
        v.button("connect", "Connecting…" if joining else "Connect",
                 (77, 470, 500, 54), primary=True, enabled=not joining)
        if app.message:
            v.label(app.message, 78, 548, 17, RED, width=500)
        if app.test_mode:
            v.label(f"Simulation on   ·   {app.delay} ms   ·   {app.loss}% loss", 78, 604, 17, MINT)
        v.label("Use 127.0.0.1 when running both on this computer.", 78, 650, 17, MUTED)
