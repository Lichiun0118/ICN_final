from client.i18n import tr
from client.ui.theme import GOLD, LINE, MINT, MUTED, player_name


def draw(v, app):
    client = app.client
    v.label(tr("Match Results"), 72, 56, 59, bold=True)
    result = client.result
    if result is None:
        v.label(tr("Waiting for the server’s result…"), 76, 159, 26, MUTED)
    else:
        names = ", ".join(player_name(client, pid) for pid in result["winners"])
        title = (tr("Winner  ·  {names}", names=names) if len(result["winners"]) == 1 else
                 tr("Draw  ·  {names}", names=names) if names else tr("Draw  ·  No survivors"))
        v.label(title, 76, 149, 32, GOLD, bold=True, width=1160)
        v.rect((72, 218, 1176, 435), border=LINE)
        for x, text in ((111, "RANK"), (250, "PLAYER"), (760, "SURVIVAL TIME"), (1057, "HP")):
            v.label(tr(text), x, 240, 17, MUTED, bold=True)
        for index, (pid, rank, elapsed, hp) in enumerate(result["ranks"]):
            y = 275 + index * 45
            v.rect((97, y, 1126, 39), (29, 43, 45), radius=7)
            ink = MINT if pid in result["winners"] else MUTED
            v.label(str(rank), 112, y + 19, 21, ink, align="midleft")
            v.label(player_name(client, pid), 250, y + 19, 21, align="midleft", width=490)
            v.label(f"{elapsed / 1000:.2f} s", 760, y + 19, 21, align="midleft")
            v.label(str(hp), 1057, y + 19, 21, align="midleft")
    host = client.host == client.id
    v.button("return", tr("Return to Lobby"), (72, 705, 240, 54), primary=True, enabled=host)
    if not host:
        v.label(tr("Waiting for the host to reopen the lobby."), 335, 722, 19, MUTED)
    v.button("disconnect", tr("Disconnect"), (1033, 705, 215, 54))
