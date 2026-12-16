from client.ui.theme import CARD, GOLD, LINE, MINT, MUTED, RED, TEXT, player_name, time_label
from shared import config as C


def bar(v, x, y, value, fill):
    v.rect((x, y, 205, 8), CARD, radius=4)
    if value > 0:
        v.rect((x, y, max(1, round(205 * min(100, value) / 100)), 8), fill, radius=4)


def draw(v, app, state, now):
    c = app.client
    v.label("LAST ZONE", 25, 18, 31, MINT, bold=True)
    v.label(f"{time_label(state['left'])} remaining", 1009, 28, 24, align="topright")
    v.rect((1050, 75, 245, 700), border=LINE)
    x = 1070
    own = next((p for p in state["p"] if p[0] == c.id), None)
    alive = sum(bool(p[5] & 1) for p in state["p"])
    v.label("PLAYERS ALIVE", x, 94, 15, MUTED, bold=True)
    v.label(str(alive), x, 117, 44, bold=True)
    watch = app.spectating
    if own and own[5] & 1:
        v.label(f"Health   {own[3]} HP", x, 188, 18)
        hp = own[3] * 100 / C.MAX_HP
        stamina = round(own[4] * 100 / C.MAX_STAMINA)
        bar(v, x, 220, hp, RED if hp < 30 else MINT)
        v.label(f"Stamina   {stamina}%", x, 245, 18)
        bar(v, x, 277, stamina, GOLD)
    else:
        v.label("SPECTATING", x, 188, 18, GOLD, bold=True)
        v.label(player_name(c, watch) if watch else "Arena view", x, 216, 20, width=200)
        v.label("Q / E   Cycle survivors", x, 248, 15, MUTED)
    v.label(f"Zone stage {state['stage'] + 1}  ·  {time_label(state['next'])}", x, 314, 19, MINT)
    ping = c.latency.current
    v.label(f"RTT   {ping:.0f} ms" if ping is not None else "RTT   …", x, 352, 19)
    if app.overlay:
        data = c.stats.row(c.latency, c.rates)
        average, low, high = (data[key] for key in ("average_rtt_ms", "min_rtt_ms", "max_rtt_ms"))
        summary = f"{average:.0f} / {low:.0f} / {high:.0f}" if average is not None else "…"
        rows = [
            f"Sent / received   {data['sent_packets']} / {data['received_packets']}",
            f"RX   {data['received_bytes']:,} B",
            f"RTT avg/min/max   {summary}",
            f"Estimated loss   {data['estimated_loss_pct']:.1f}%",
            f"Old frames   {data['out_of_order_packets']}",
            f"Interp   {c.interpolation.delay * 1000:.0f} ms · hold {c.interpolation.starved_pct:.1f}%",
            f"Tick / snapshot   {data['server_tick_hz']:.1f} / {data['snapshot_hz']:.1f} Hz",
            f"Max STATE   {data['max_state_bytes']} B",
            f"Retries   {c.reliable.retries}",
            "Prediction   " + (f"{c.prediction_error:.1f} px" if c.prediction_error is not None
                               else "off"),
        ]
        for index, line in enumerate(rows):
            v.label(line, x, 391 + index * 21, 15, MUTED, width=208)
    notes = [(pid, cause) for stamp, pid, cause in c.notes if now - stamp < 5]
    for index, (pid, cause) in enumerate(notes[-3:]):
        reason = {"zone": "eliminated", "left": "left the match", "timeout": "timed out"}[cause]
        v.label(f"{player_name(c, pid)} {reason}", x, 605 + index * 23, 15, RED, width=205)
    v.button("disconnect", "Disconnect", (1070, 707, 205, 42))
    v.label("WASD   Move     ·     Shift   Dash     ·     F3   Network stats", 25, 789, 16, MUTED)
