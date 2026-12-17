"""Lobby, matches, and authoritative snapshots over the UDP transport."""
import logging
from random import Random

from network.reliability import event_id
from server.game_manager import Match, queue_input
from server.lobby_manager import host_id, start_error
from server.udp_server import UDPServer
from shared import config as C
from shared.protocol import COUNTDOWN, LOBBY, PLAYING, RESULTS, packet

LOG = logging.getLogger("lastzone.server")


class GameServer(UDPServer):
    def __init__(self, host=C.HOST, port=C.PORT, rules=None, seed=None):
        super().__init__(host, port, rules)
        self.rng = Random(seed)
        self.phase = LOBBY
        self.epoch = self.sync = self.tick = self.frame = 0
        self.next_lobby = self.next_tick = self.countdown_end = 0.0
        self.match = None
        self.chat_seq = 0  # numbers chat messages so every client shows them in one order
        self.return_requested = False
        self.result_ready_at = 0.0
        self.rate_started = None
        self.rate_tick = self.rate_frame = 0
        self.rates = [C.TICK_RATE * 10, C.SNAPSHOT_RATE * 10]

    def accept_new(self):
        return self.phase == LOBBY

    def joined(self, player, now):
        self.next_lobby = now
        if self.phase == PLAYING:
            player.reliable.queue("MATCH_START", now, epoch=self.epoch,
                                  duration=self.rules.duration * 1000, speed=self.rules.speed)
        if self.phase == RESULTS:
            player.reliable.queue("MATCH_END", now, epoch=self.epoch, **self.match.result)

    def set_phase(self, phase, now):
        self.phase = phase
        self.epoch += 1
        self.next_lobby = now
        LOG.info("Phase %s (epoch %d)", ("lobby", "countdown", "match", "results")[phase],
                 self.epoch)

    def ready_reset(self):
        for p in self.players.members.values():
            p.ready = False
            p.ready_rev = -1

    def disconnect(self, p, now, voluntary):
        p.keys = 0
        p.steps.clear()
        p.ready = False
        p.disconnected, p.voluntary = now, voluntary
        self.next_lobby = now
        LOG.info("Player %d %s", p.id, "left" if voluntary else "timed out")
        if voluntary:
            if self.phase == PLAYING:
                self.match.eliminate(p, "left")
            self.players.remove(p)
            self.leave_acks[p.address] = (p.id, p.key, now + C.RELIABLE_TIMEOUT * 2)
        if self.phase == COUNTDOWN:
            self.set_phase(LOBBY, now)
            self.ready_reset()

    def check_connections(self, now):
        for p in list(self.players.members.values()):
            if p.connected and now - p.last_seen >= C.CONNECTION_TIMEOUT:
                self.disconnect(p, now, voluntary=False)
            elif not p.connected and now - p.disconnected >= C.RECONNECT_WINDOW:
                if self.phase == PLAYING:
                    self.match.eliminate(p, "timeout")
                self.players.remove(p)
                self.next_lobby = now

    def command(self, p, msg, now):
        kind = msg["t"]
        if kind == "LEAVE":
            self.disconnect(p, now, voluntary=True)
            return
        if kind == "CHAT":
            self.chat(p, msg["text"], msg["eid"], now)
            return
        if msg["epoch"] != self.epoch:
            return
        if kind == "READY" and self.phase == LOBBY:
            if msg["rev"] > p.ready_rev:
                p.ready, p.ready_rev = msg["ready"], msg["rev"]
                self.next_lobby = now
        elif kind == "START_REQUEST" and self.phase == LOBBY:
            error = start_error(self.players.members.values(), p.id)
            if error:
                self.error(p.address, error, msg["eid"])
            else:
                self.countdown_end = now + C.COUNTDOWN
                self.set_phase(COUNTDOWN, now)
        elif kind == "RETURN_LOBBY" and self.phase == RESULTS:
            if p.id != host_id(self.players.members.values()):
                self.error(p.address, "Waiting for the host to reopen the lobby.", msg["eid"])
            else:
                self.return_requested = True
        elif kind == "INPUT" and self.phase == PLAYING and p.alive:
            queue_input(p, msg["seq"], msg["keys"], msg["dash"], msg["hist"])

    def chat(self, p, text, eid, now):
        # Token bucket per player: a short burst is fine, flooding the room is not.
        p.chat_tokens = min(C.CHAT_BURST, p.chat_tokens + (now - p.chat_time) / C.CHAT_INTERVAL)
        p.chat_time = now
        if p.chat_tokens < 1:
            self.error(p.address, "You are sending messages too fast.", eid)
            return
        p.chat_tokens -= 1
        self.chat_seq += 1
        for member in self.players.members.values():
            if member.connected:
                member.reliable.queue("CHAT", now, n=self.chat_seq, name=p.name, text=text,
                                      **{"from": p.id})

    def broadcast(self, message):
        for p in self.players.members.values():
            if p.connected:
                self.send(message, p.address)

    def reliable_broadcast(self, kind, now, **fields):
        for p in self.players.members.values():
            if p.connected:
                p.reliable.queue(kind, now, epoch=self.epoch, **fields)

    def lobby_state(self, now):
        self.sync += 1
        roster = self.match.players if self.match is not None else self.players.members.values()
        count = max(0, round((self.countdown_end - now) * 1000)) if self.phase == COUNTDOWN else 0
        return packet("LOBBY_STATE", sync=self.sync, epoch=self.epoch, phase=self.phase,
                      count=count, max=self.rules.max_players,
                      host=host_id(self.players.members.values()),
                      players=[[p.id, p.name, p.color, p.ready, p.connected] for p in roster])

    def snapshot(self, now):
        self.frame += 1
        if self.rate_started is None:
            self.rate_started, self.rate_tick, self.rate_frame = now, self.tick, self.frame
        duration = now - self.rate_started
        if duration >= 1:
            self.rates = [round(10 * (current - previous) / duration) for current, previous in
                          ((self.tick, self.rate_tick), (self.frame, self.rate_frame))]
            self.rate_started, self.rate_tick, self.rate_frame = now, self.tick, self.frame
        match = self.match
        elapsed = match.elapsed
        rows = [[p.id, round(p.x), round(p.y), max(1, round(p.hp)) if p.alive else 0,
                 round(p.stamina), int(p.alive) | (int(p.connected) << 1) | (int(p.boost_left > 0) << 2)
                 | (int(p.push_left > 0) << 3) | (int(p.lag_left > 0) << 4)
                 | (int(p.reflect_left > 0) << 5)]
                for p in match.players]
        self.broadcast(packet("STATE", epoch=self.epoch, tick=self.tick, frame=self.frame,
                              time=round(elapsed * 1000), left=round((self.rules.duration - elapsed) * 1000),
                              zone=match.zone.packed(), stage=match.zone.index,
                              next=max(0, round((match.zone.ends - elapsed) * 1000)),
                              p=rows, ack=[[p.id, p.applied_seq, round(p.dash_left * 1000), p.push_x, p.push_y,
                                    round(p.push_left * 1000)] for p in match.players],
                              i=[[i.id, i.kind, i.x, i.y] for i in match.items.active],
                              rates=self.rates))

    def update(self, now):
        self.check_connections(now)
        if self.phase == COUNTDOWN and now >= self.countdown_end:
            try:
                self.match = Match(self.players.members.values(), self.rules, self.rng)
            except ValueError as exc:
                LOG.error("%s", exc)
                self.broadcast(packet("ERROR", reply=None, message=str(exc)))
                self.set_phase(LOBBY, now)
                self.ready_reset()
            else:
                self.set_phase(PLAYING, now)
                self.next_tick = now
                self.rate_started = None
                self.reliable_broadcast("MATCH_START", now, duration=self.rules.duration * 1000,
                                        speed=self.rules.speed)
                self.snapshot(now)
        # Catch up briefly after scheduling delays, then let the next update run.
        for _ in range(5):
            if self.phase != PLAYING or now < self.next_tick:
                break
            self.next_tick += 1 / C.TICK_RATE
            self.tick += 1
            self.match.advance(now)
            for kind, fields in self.match.events:
                self.reliable_broadcast(kind, now, **fields)
                if kind == "PLAYER_ELIMINATED":
                    LOG.info("Player %s eliminated (%s)", fields["player"], fields["cause"])
            self.match.events.clear()
            if self.match.result is not None:
                self.set_phase(RESULTS, now)
                self.return_requested = False
                self.result_ready_at = now + C.RESULT_MIN_DISPLAY
                self.reliable_broadcast("MATCH_END", now, **self.match.result)
                LOG.info("Winners: %s", self.match.result["winners"])
            elif (self.match.steps * C.SNAPSHOT_RATE // C.TICK_RATE
                  > (self.match.steps - 1) * C.SNAPSHOT_RATE // C.TICK_RATE):
                self.snapshot(now)
        if (self.phase == RESULTS and self.return_requested and now >= self.result_ready_at
                and not any(pending.message["t"] == "MATCH_END"
                            for player in self.players.members.values() if player.connected
                            for pending in player.reliable.pending.values())):
            self.ready_reset()
            self.match = None
            self.set_phase(LOBBY, now)
        if self.phase in (PLAYING, RESULTS) and not self.players.members:
            self.match = None
            self.set_phase(LOBBY, now)
        if now >= self.next_lobby:
            self.broadcast(self.lobby_state(now))
            self.next_lobby = now + C.LOBBY_INTERVAL
        super().update(now)

    def close(self):
        if not self.closed:
            shutdown = packet("SHUTDOWN", eid=event_id())
            for _ in range(3):
                self.broadcast(shutdown)
        super().close()
