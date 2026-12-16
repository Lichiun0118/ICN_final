import math

from client.i18n import tr
from client.ui import chat
from client.ui.theme import LINE, MUTED, MINT, RED, TEXT
from shared import config as C
from shared.protocol import COUNTDOWN


def draw(v, app, now):
    client = app.client
    v.label(tr("Lobby"), 72, 63, 61, bold=True)
    v.label(tr("{count} / {capacity} connected", count=sum(row[4] for row in client.lobby),
               capacity=client.capacity),
            76, 144, 24, MINT)
    if app.hosted:
        v.label(tr("Room address  {address}", address=f"{app.hosted.address}:{app.hosted.port}"), 1243, 158,
                20, MINT, bold=True, align="topright")
    else:
        v.label(f"{app.fields['host']}:{app.fields['port']}", 1243, 158,
                20, MUTED, align="topright")
    v.rect((72, 204, 700, 465), border=LINE)
    v.label(tr("PLAYER"), 112, 231, 16, MUTED, bold=True)
    v.label(tr("STATUS"), 606, 231, 16, MUTED, bold=True)
    for index, (pid, name, color, ready, connected) in enumerate(client.lobby):
        y = 270 + index * 45
        v.rect((92, y, 660, 39), (30, 44, 46), radius=6)
        v.rect((107, y + 10, 19, 19), C.COLORS[color], radius=9)
        v.label(name, 141, y + 19, 21, align="midleft", width=290)
        if pid == client.id:
            v.label(tr("YOU"), 448, y + 19, 15, MUTED, align="midleft")
        if pid == client.host:
            v.label(tr("HOST"), 512, y + 19, 15, MINT, bold=True, align="midleft")
        status = tr("Reconnecting…" if not connected else "Ready|status" if ready else "Not ready")
        v.label(status, 606, y + 19, 18, MINT if ready and connected else MUTED, align="midleft",
                width=140)
    chat.draw(v, app, now, (792, 204, 456, 465))
    mine = next((row for row in client.lobby if row[0] == client.id), None)
    ready = app.requested_ready if app.requested_ready is not None else bool(mine and mine[3])
    waiting = client.phase != COUNTDOWN
    eligible = len(client.lobby) >= C.MIN_PLAYERS and all(row[3] and row[4] for row in client.lobby)
    v.button("ready", tr("Unready" if ready else "Ready"), (72, 707, 215, 52),
             primary=True, enabled=waiting and mine is not None)
    v.button("start", tr("Start Game"), (303, 707, 215, 52), enabled=waiting and eligible
             and client.host == client.id)
    v.button("disconnect", tr("Disconnect"), (1033, 707, 215, 52))
    if client.phase == COUNTDOWN:
        count = max(1, math.ceil(client.countdown_deadline - now))
        v.label(tr("Starting in {count}", count=count), 660, 732, 27, MINT, bold=True, align="center")
    elif client.error and not chat.is_chat_error(client.error):
        v.label(tr(client.error), 780, 732, 18, RED, align="center", width=465)
    else:
        v.label(tr("Everyone must be ready to start."), 775, 733, 18, MUTED, align="center")
