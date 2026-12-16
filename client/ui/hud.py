from client.i18n import tr
from client.ui.theme import CARD, GOLD, LINE, MINT, MUTED, RED, TEXT, player_name, time_label
from shared import config as C


def bar(v, x, y, value, fill):
    v.rect((x, y, 205, 8), CARD, radius=4)
    if value > 0:
        v.rect((x, y, max(1, round(205 * min(100, value) / 100)), 8), fill, radius=4)


def draw(v, app, state, now):
    c = app.client
    v.label("LAST ZONE", 25, 18, 31, MINT, bold=True)
    v.label(tr("{time} remaining", time=time_label(state["left"])), 1009, 28, 24, align="topright")
    v.rect((1050, 75, 245, 700), border=LINE)
    x = 1070
    own = next((p for p in state["p"] if p[0] == c.id), None)
    alive = sum(bool(p[5] & 1) for p in state["p"])
    v.label(tr("PLAYERS ALIVE"), x, 94, 15, MUTED, bold=True)
    v.label(str(alive), x, 117, 44, bold=True)
    watch = app.spectating
    if own and own[5] & 1:
        v.label(tr("Health   {hp} HP", hp=own[3]), x, 188, 18)
        hp = own[3] * 100 / C.MAX_HP
        stamina = round(own[4] * 100 / C.MAX_STAMINA)
        bar(v, x, 220, hp, RED if hp < 30 else MINT)
        v.label(tr("Stamina   {value}%", value=stamina), x, 245, 18)
        bar(v, x, 277, stamina, GOLD)
    else:
        v.label(tr("SPECTATING"), x, 188, 18, GOLD, bold=True)
        v.label(player_name(c, watch) if watch else tr("Arena view"), x, 216, 20, width=200)
        v.label(tr("Q / E   Cycle survivors"), x, 248, 15, MUTED)
    v.label(tr("Zone stage {stage}  ·  {time}", stage=state["stage"] + 1, time=time_label(state["next"])), x, 314, 19, MINT)
    ping = c.latency.current
    v.label(f"RTT   {ping:.0f} ms" if ping is not None else "RTT   …", x, 352, 19)
    if app.overlay:
        data = c.stats.row(c.latency, c.rates)
        average, low, high = (data[key] for key in ("average_rtt_ms", "min_rtt_ms", "max_rtt_ms"))
        summary = f"{average:.0f} / {low:.0f} / {high:.0f}" if average is not None else "…"
        rows = [
            tr("Sent / received   {sent} / {received}", sent=data["sent_packets"],
               received=data["received_packets"]),
            f"RX   {data['received_bytes']:,} B",
            tr("RTT avg/min/max   {summary}", summary=summary),
            tr("Estimated loss   {value}%", value=f"{data['estimated_loss_pct']:.1f}"),
            tr("Old frames   {value}", value=data["out_of_order_packets"]),
            tr("Interp   {delay} ms · hold {hold}%", delay=f"{c.interpolation.delay * 1000:.0f}",
               hold=f"{c.interpolation.starved_pct:.1f}"),
            tr("Tick / snapshot   {tick} / {snapshot} Hz", tick=f"{data['server_tick_hz']:.1f}",
               snapshot=f"{data['snapshot_hz']:.1f}"),
            tr("Max STATE   {value} B", value=data["max_state_bytes"]),
            tr("Retries   {value}", value=c.reliable.retries),
            tr("Prediction   {value}", value=f"{c.prediction_error:.1f} px"
               if c.prediction_error is not None else tr("off")),
        ]
        for index, line in enumerate(rows):
            v.label(line, x, 391 + index * 21, 14, MUTED, width=212)
    notes = [(pid, cause) for stamp, pid, cause in c.notes if now - stamp < 5]
    for index, (pid, cause) in enumerate(notes[-3:]):
        reason = tr({"zone": "eliminated", "left": "left the match", "timeout": "timed out"}[cause])
        v.label(f"{player_name(c, pid)} {reason}", x, 605 + index * 23, 15, RED, width=205)
    v.button("disconnect", tr("Disconnect"), (1070, 707, 205, 42))
    v.label(tr("WASD   Move     ·     Shift   Dash     ·     Enter   Chat     ·     F3   Network stats"),
            25, 789, 16, MUTED)
