"""Fixed-step authoritative match rules."""
from math import cos, hypot, sin, tau
from random import Random

from server.item_manager import Items
from server.zone_manager import Zone
from shared import config as C
from shared.geometry import clear
from shared.movement import advance_body


def queue_input(player, seq, keys, dash_seq):
    """Queue one INPUT as one movement tick. Seqs lost on the way repeat the newest keys."""
    if seq <= player.input_seq:
        return
    dash = dash_seq > player.dash_seq
    if dash:
        player.dash_seq = dash_seq
    if player.input_seq >= 0:
        for missing in range(max(player.input_seq + 1, seq - C.INPUT_GAP_FILL), seq):
            # A dash first seen after a gap was most likely pressed in the earliest lost INPUT.
            player.steps.append((missing, keys, dash))
            dash = False
    player.input_seq, player.keys = seq, keys
    player.steps.append((seq, keys, dash))
    while len(player.steps) > C.INPUT_QUEUE:
        player.steps.popleft()


def spawn_positions(amount):
    cx, cy, radius = C.MAP_WIDTH / 2, C.MAP_HEIGHT / 2, C.ZONE_STAGES[0][2] * 0.75
    for offset in range(36):
        angles = [tau * (index / amount + offset / 36) for index in range(amount)]
        positions = [(cx + radius * cos(angle), cy + radius * sin(angle)) for angle in angles]
        if all(clear(x, y, C.PLAYER_RADIUS) for x, y in positions):
            return positions
    raise ValueError("Configured obstacles block all starting positions.")


class Match:
    def __init__(self, roster, rules, rng=None):
        self.players = list(roster)
        rng = rng or Random()
        self.rules = rules
        self.zone = Zone(rules.duration, rng)
        self.items = Items(rng)
        self.steps = 0
        self.events = []
        self.result = None
        for player, (x, y) in zip(self.players, spawn_positions(len(self.players))):
            player.x, player.y = x, y
            player.hp, player.stamina = C.MAX_HP, C.MAX_STAMINA
            player.alive, player.died_at = True, 0
            player.input_seq, player.keys, player.applied_seq = -1, 0, 0
            player.steps.clear()
            player.input_budget = 0
            player.dash_left = player.boost_left = 0
        for _ in range(min(3, C.ITEM_LIMIT)):
            self.items.spawn(self.zone)
        self.items.next_spawn = C.ITEM_INTERVAL

    @property
    def elapsed(self):
        return min(self.rules.duration, self.steps / C.TICK_RATE)

    def eliminate(self, player, cause):
        if player.alive:
            player.alive = False
            player.hp, player.died_at, player.keys = 0, self.elapsed, 0
            self.events.append(("PLAYER_ELIMINATED", {"player": player.id, "cause": cause}))

    def advance_player(self, p, dt, now):
        # Apply each queued INPUT as exactly one tick, as the client prediction did. An
        # average of one per tick, with a small burst, absorbs jitter but blocks speed-ups.
        if not p.connected:
            p.steps.clear()
        p.input_budget = min(C.INPUT_BURST, p.input_budget + 1)
        while p.steps and p.input_budget >= 1:
            seq, keys, dash = p.steps.popleft()
            p.input_budget -= 1
            advance_body(p, keys, dash, self.rules.speed, p.boost_left > 0, dt)
            p.applied_seq = seq
        p.boost_left = max(0, round(p.boost_left - dt, 6))
        if not self.zone.contains(p.x, p.y):
            p.hp = max(0, p.hp - self.rules.damage * dt)
            if p.hp <= 1e-8:
                self.eliminate(p, "zone")

    def advance(self, now):
        if self.result is not None:
            return
        self.steps += 1
        if self.zone.update(self.elapsed):
            self.events.append(("ZONE_UPDATE", {"stage": self.zone.index,
                                                 "target": self.zone.packed(target=True),
                                                 "end": round(self.zone.ends * 1000)}))
        for player in self.players:
            if player.alive:
                self.advance_player(player, 1 / C.TICK_RATE, now)
        self.items.update(self.elapsed, self.players, self.zone)
        alive = sum(p.alive for p in self.players)
        if alive <= 1 or self.elapsed >= self.rules.duration:
            self.result = self.rank()

    def rank(self):
        cx, cy, _ = self.zone.current

        def score(p):
            if p.alive:
                return 0, -round(p.hp, 6), round(hypot(p.x - cx, p.y - cy), 6)
            return 1, -p.died_at, 0

        ranked = sorted(self.players, key=score)
        ranks, winners = [], []
        previous = None
        for position, player in enumerate(ranked, 1):
            current = score(player)
            if current != previous:
                rank = position
            previous = current
            if rank == 1 and player.alive:
                winners.append(player.id)
            survival = self.elapsed if player.alive else player.died_at
            hp = max(1, round(player.hp)) if player.alive else 0
            ranks.append([player.id, rank, round(survival * 1000), hp])
        return {"winners": winners, "ranks": ranks}
