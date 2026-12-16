"""Chat panel for the lobby and results, and a fading overlay over the arena."""
from client.i18n import tr
from client.ui.theme import FIELD, LINE, MINT, MUTED, RED, TEXT
from shared import config as C

TOO_FAST = "You are sending messages too fast."
SIZE, LINE_HEIGHT, INPUT_HEIGHT = 16, 23, 34


def is_chat_error(message):
    return message == TOO_FAST


def wrap(v, text, width, first_width):
    """Split text into lines that fit, by character so Chinese without spaces wraps too."""
    lines, current, limit = [], "", first_width
    for char in text:
        if current and v.text_width(current + char, SIZE) > limit:
            lines.append(current)
            current, limit = "", width
        current += char
    lines.append(current)
    return lines


def draw(v, app, now, box, *, overlay=False):
    c = app.client
    x, y, width, height = box
    typing = app.focus == "chat"
    inner = width - 24
    if not overlay:
        v.rect(box, border=LINE)
        v.label(tr("CHAT"), x + 18, y + 22, 16, MUTED, bold=True)
    colors = {row[0]: C.COLORS[row[2]] for row in c.lobby}
    rows = []  # (player color or None, name, text) per drawn line
    for stamp, pid, name, text in c.chat.lines:
        if overlay and not typing and now - stamp >= C.CHAT_SHOW:
            continue
        head = f"{name}: "
        parts = wrap(v, text, inner, inner - v.text_width(head, SIZE))
        rows.append((colors.get(pid, MUTED), head, parts[0]))
        rows.extend((None, "", part) for part in parts[1:])
    bottom = y + height - INPUT_HEIGHT - 10
    top = y + 48 if not overlay else y
    rows = rows[-max(0, (bottom - top) // LINE_HEIGHT):]
    line_y = bottom - len(rows) * LINE_HEIGHT
    if overlay and rows:
        v.rect((x, line_y - 6, width, len(rows) * LINE_HEIGHT + 10), (16, 24, 26), radius=6)
    for color, head, text in rows:
        middle = line_y + LINE_HEIGHT / 2
        offset = 12
        if head:
            offset += v.label(head, x + 12, middle, SIZE, color, align="midleft")
        v.label(text, x + offset, middle, SIZE, TEXT, align="midleft")
        line_y += LINE_HEIGHT
    field = (x, y + height - INPUT_HEIGHT, width, INPUT_HEIGHT)
    middle = y + height - INPUT_HEIGHT / 2
    if not typing and overlay:
        return
    # A hint, or the rate limit error, sits at the right end of the input field.
    hint, ink = ((tr(TOO_FAST), RED) if is_chat_error(c.error) else
                 (tr("Enter   Send     ·     Esc   Cancel"), MUTED) if typing else ("", MUTED))
    room = inner - (v.text_width(hint, 13) + 16 if hint else 0)
    if typing:
        v.rect(field, FIELD, radius=6, border=MINT)
        caret = "|" if int(now * 2) % 2 == 0 else ""
        shown = app.chat_text
        while shown and v.text_width(shown + caret, SIZE) > room:
            shown = shown[1:]
        v.label(shown + caret, x + 12, middle, SIZE, TEXT, align="midleft")
    else:
        v.rect(field, FIELD, radius=6, border=LINE)
        v.label(tr("Press Enter to chat"), x + 12, middle, SIZE, MUTED, align="midleft")
    if hint:
        v.label(hint, x + width - 12, middle, 13, ink, align="midright")
