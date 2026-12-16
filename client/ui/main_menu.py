import pygame as pg

from client.i18n import LANGUAGE_NAMES, on_off, tr
from shared import config as C
from client.ui.theme import BG, PANEL, CARD, LINE, MINT, MUTED, TEXT, RED


def backdrop(v):
    v.rect((674, 68, 598, 684), PANEL, 24, LINE)
    for x in range(696, 1260, 28):
        v.line((34, 48, 51), (x, 93), (x, 725))
    for y in range(94, 740, 28):
        v.line((34, 48, 51), (698, y), (1246, y))
    v.circle((28, 57, 49), (971, 417), 217)
    for radius, color in ((217, MINT), (164, (69, 125, 107)), (105, (57, 102, 86))):
        v.circle(color, (971, 417), radius, 2)
    v.line(LINE, (958, 417), (983, 417), 2)
    v.line(LINE, (971, 404), (971, 429), 2)
    for x, y, color in ((852, 320, MINT), (1105, 479, (246, 191, 115)),
                        (1016, 352, (121, 190, 255)), (1150, 600, RED)):
        v.circle(BG, (x, y), 15)
        v.circle(color, (x, y), 10)
    v.label("SURVIVAL MAP", 701, 98, 16, MUTED, bold=True)
    v.label(f"{C.MAP_WIDTH} × {C.MAP_HEIGHT}", 1246, 718, 16, MUTED, align="topright")


def draw(v, app):
    s = app.settings
    if app.page in ("settings", "hostgame"):
        v.rect((674, 68, 598, 684), PANEL, 24, LINE)
    else:
        backdrop(v)
    if app.page == "menu":
        v.label("LAST", 72, 119, 123, TEXT, bold=True)
        v.label("ZONE", 68, 221, 123, MINT, bold=True)
        v.label(tr("Online survival arena"), 79, 377, 25, MUTED)
        v.button("join", tr("Join Game"), (77, 440, 414, 55), primary=True)
        v.button("hostgame", tr("Host Game"), (77, 509, 414, 55))
        v.button("settings", tr("Settings"), (77, 578, 414, 55))
        v.button("quit", tr("Quit Game"), (77, 647, 414, 55))
        return

    v.button("menu", tr("‹  Main Menu"), (75, 86, 161, 40))
    if app.page == "settings":
        interp = tr("Auto") if s["interp"] == "auto" else f"{s['interp']} ms"
        v.label(tr("Settings"), 74, 150, 54, bold=True)
        v.label(tr("General"), 77, 240, 25, bold=True)
        v.button("set:language", tr("Language  {value}", value=LANGUAGE_NAMES[s["language"]]),
                 (77, 285, 500, 46))
        v.button("set:overlay", tr("Debug overlay  {value}", value=on_off(s["overlay"])),
                 (77, 341, 500, 46))
        v.label(tr("F3 toggles network statistics during a match."), 78, 396, 17, MUTED)
        v.label(tr("Display"), 77, 450, 25, bold=True)
        v.button("set:fullscreen", tr("Fullscreen  {value}", value=on_off(s["fullscreen"])),
                 (77, 495, 500, 46))
        v.button("set:fps", tr("Frame rate cap  {value} FPS", value=s["fps"]), (77, 551, 500, 46))
        v.button("set:quality", tr("Graphics quality  {value}", value=tr(s["quality"].title())),
                 (77, 607, 500, 46))
        v.label(tr("F11 toggles fullscreen at any time."), 78, 662, 17, MUTED)
        v.label(tr("High draws at your screen's resolution; Low is the lightest."), 78, 685, 17, MUTED,
                width=560)
        v.label(tr("Click a setting to cycle its presets. Settings are saved on this computer."),
                78, 740, 17, MUTED, width=560)

        x, w = 712, 522
        v.label(tr("Network techniques"), x, 100, 25, bold=True)
        v.button("set:prediction", tr("Client-side prediction  {value}", value=on_off(s["prediction"])),
                 (x, 145, w, 46), primary=s["prediction"])
        v.button("set:interp", tr("Interpolation delay  {value}", value=interp), (x, 201, w, 46))
        v.label(tr("Prediction moves your character at once; off waits for the server."),
                x + 1, 258, 16, MUTED, width=w)
        v.label(tr("Auto follows measured jitter; fixed values are for comparison."),
                x + 1, 281, 16, MUTED, width=w)
        v.label(tr("These apply from the next connection."), x + 1, 304, 16, MUTED, width=w)
        v.label(tr("Network simulation"), x, 368, 25, bold=True)
        v.button("set:test_mode", tr("Test mode  {value}", value=on_off(s["test_mode"])),
                 (x, 413, w, 46), primary=s["test_mode"])
        on = s["test_mode"]
        v.button("set:delay", tr("One-way delay  {value} ms", value=s["delay"]), (x, 469, w, 46), enabled=on)
        v.button("set:loss", tr("Packet loss  {value}%", value=s["loss"]), (x, 525, w, 46), enabled=on)
        v.button("set:reorder", tr("Reordering  {value}", value=on_off(s["reorder"])),
                 (x, 581, w, 46), enabled=on)
    elif app.page == "hostgame":
        v.label(tr("Host Game"), 74, 150, 54, bold=True)
        starting = app.client is not None and app.client.status == "connecting"
        v.field("name", tr("PLAYER NAME"), app.fields["name"], (77, 280, 500, 49), app.focus == "name")
        v.field("port", tr("UDP PORT"), app.fields["port"], (77, 377, 133, 49), app.focus == "port")
        v.button("create", tr("Starting…") if starting else tr("Create Room"),
                 (77, 470, 500, 54), primary=True, enabled=not starting)
        if app.message:
            v.label(tr(app.message), 78, 548, 17, RED, width=500)
        for index, line in enumerate((
                "The room runs inside this game, so no separate server is needed.",
                "Friends on the same network join with this computer's address,",
                "shown in the lobby. Allow Python through Windows Firewall if asked.",
                "Leaving the lobby closes the room for everyone.")):
            v.label(tr(line), 78, 608 + index * 22, 17, MUTED, width=560)

        x, w = 712, 522
        minutes, seconds = divmod(s["duration"], 60)
        v.label(tr("Room rules"), x, 100, 25, bold=True)
        v.button("set:max_players", tr("Max players  {value}", value=s["max_players"]), (x, 145, w, 46))
        v.button("set:duration", tr("Match length  {value}", value=f"{minutes}:{seconds:02d}"),
                 (x, 201, w, 46))
        v.button("set:speed", tr("Move speed  {value}", value=s["speed"]), (x, 257, w, 46))
        v.button("set:damage", tr("Zone damage  {value} HP/s", value=s["damage"]), (x, 313, w, 46))
        v.label(tr("Rules apply to rooms you host. Click to cycle."), x + 1, 374, 16, MUTED, width=w)
    else:
        v.label(tr("Join Game"), 74, 150, 54, bold=True)
        joining = app.client is not None and app.client.status == "connecting"
        for action, title, box in (
            ("name", "PLAYER NAME", (77, 280, 500, 49)),
            ("host", "SERVER ADDRESS", (77, 377, 350, 49)),
            ("port", "UDP PORT", (444, 377, 133, 49)),
        ):
            v.field(action, tr(title), app.fields[action], box, app.focus == action)
        v.button("connect", tr("Connecting…") if joining else tr("Connect"),
                 (77, 470, 500, 54), primary=True, enabled=not joining)
        if app.message:
            v.label(tr(app.message), 78, 548, 17, RED, width=500)
        if app.test_mode:
            v.label(tr("Simulation on   ·   {delay} ms   ·   {loss}% loss", delay=app.delay, loss=app.loss),
                    78, 604, 17, MINT)
        v.label(tr("Use 127.0.0.1 when running both on this computer."), 78, 650, 17, MUTED)
