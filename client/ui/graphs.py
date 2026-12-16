"""Live line graphs of RTT, snapshot loss and interpolation delay over the last 30 s (F3)."""
from client.i18n import tr
from client.ui.theme import GOLD, LINE, MINT, MUTED, RED
from network.history import SPAN

GRAPHS = (  # sample index, title, unit, color, smallest top of scale
    (1, "RTT", "ms", MINT, 50),
    (2, "Snapshot loss", "%", RED, 10),
    (3, "Interpolation delay", "ms", GOLD, 150),
)


def scale_top(peak, floor):
    """A round top for the y axis: 1, 2 or 5 times a power of ten."""
    top = max(peak, floor)
    step = 1
    while True:
        for factor in (1, 2, 5):
            if step * factor >= top:
                return step * factor
        step *= 10


def draw(v, history, now, box):
    x, y, width, height = box
    v.rect(box, (14, 21, 23), radius=8, border=LINE)
    v.label(tr("Last {seconds} s", seconds=round(SPAN)), x + width - 12, y + 8, 13, MUTED,
            align="topright")
    pad, gap = 12, 10
    each = (height - 2 * pad - 2 * gap) / len(GRAPHS)
    for row, (index, title, unit, color, floor) in enumerate(GRAPHS):
        top = y + pad + row * (each + gap)
        points = history.series(index, now)
        current = f"{points[-1][1]:.0f} {unit}" if points else "…"
        v.label(f"{tr(title)}   {current}", x + pad, top, 14, color)
        plot = (x + pad, top + 20, width - 2 * pad - 36, each - 22)
        px, py, pw, ph = plot
        ceiling = scale_top(max((value for _, value in points), default=0), floor)
        v.label(str(ceiling), px + pw + 4, py - 6, 11, MUTED)
        v.label("0", px + pw + 4, py + ph - 8, 11, MUTED)
        v.line(LINE, (px, py), (px + pw, py))
        v.line(LINE, (px, py + ph), (px + pw, py + ph))
        line = [(px + pw * (1 - ago / SPAN), py + ph * (1 - min(value, ceiling) / ceiling))
                for ago, value in points]
        if len(line) > 1:
            v.lines(color, False, line, 2)
