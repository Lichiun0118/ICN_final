from collections import deque

from client.chat import ChatLog
from client.interpolation import Interpolation
from client.prediction import Prediction
from client.udp_client import UDPClient
from network.history import NetworkHistory
from network.latency import Latency
from network.statistics import SnapshotStats
from shared import config as C
from shared.protocol import LOBBY, PLAYING, RESULTS, SERVER_EVENTS


class GameClient(UDPClient):
    def __init__(self, host, port, name, simulator=None, *, predict=True, interp="auto"):
        super().__init__(host, port, name, simulator)
        self.phase, self.epoch, self.sync = LOBBY, -1, -1
        self.lobby = []
        self.host = None
        self.capacity = C.MAX_PLAYERS
        self.countdown_deadline = 0.0
        self.result = None
        self.state = None
        self.latest_tick = -1
        self.predict, self.interp = predict, interp
        self.interpolation = self.new_interpolation()
        self.latency = Latency()
        self.history = NetworkHistory()
        self.notes = deque(maxlen=32)
        self.chat = ChatLog()
        self.next_ping = self.next_input = 0.0
        self.input_seq = self.dash_seq = self.ready_rev = 0
        self.sent_inputs = deque(maxlen=C.INPUT_REDUNDANCY)  # newest first, for INPUT.hist
        self.keys = 0
        self.duration = 0
        self.zone_target = None
        self.prediction = None
        self.leaving = None
        self.leave_deadline = 0.0

    def new_interpolation(self):
        if self.interp == "auto":
            return Interpolation(adaptive=True)
        return Interpolation(adaptive=False, delay=self.interp / 1000)

    def adopt(self, epoch, phase):
        if epoch < self.epoch:
            return False
        if epoch > self.epoch:
            self.epoch, self.phase = epoch, phase
            if phase == LOBBY:
                self.state = self.result = None
                self.notes.clear()
            elif phase == PLAYING:
                self.state = None
                self.latest_tick = -1
                self.zone_target = None
                self.prediction = None
                self.next_input = 0.0
                self.sent_inputs.clear()
                self.interpolation = self.new_interpolation()
                self.stats.snapshots = SnapshotStats()
                self.notes.clear()
        return True

    def welcome(self, msg):
        self.input_seq = max(self.input_seq, msg["input_seq"])
        self.dash_seq = max(self.dash_seq, msg["dash"])
        self.ready_rev = max(self.ready_rev, msg["ready_rev"])
        self.chat.start(msg["chat"])

    def handle(self, msg, now):
        kind = msg["t"]
        if kind in SERVER_EVENTS:
            self.send(self.authenticated("ACK", ack=msg["eid"]), now)
            if not self.reliable.first(msg["eid"], now):
                return
        if kind == "LOBBY_STATE":
            if msg["sync"] <= self.sync or not self.adopt(msg["epoch"], msg["phase"]):
                return
            self.sync = msg["sync"]
            self.lobby, self.host, self.capacity = msg["players"], msg["host"], msg["max"]
            self.countdown_deadline = now + msg["count"] / 1000
        elif kind == "MATCH_START" and self.adopt(msg["epoch"], PLAYING):
            self.duration = msg["duration"]
            if self.prediction is None and self.predict:
                self.prediction = Prediction(msg["speed"], self.dash_seq)
        elif kind == "STATE" and self.adopt(msg["epoch"], PLAYING):
            if not self.stats.snapshots.observe(msg["frame"]) or msg["tick"] <= self.latest_tick:
                return
            self.state, self.latest_tick = msg, msg["tick"]
            self.interpolation.push(msg, now)
            self.reconcile(msg)
        elif kind == "ZONE_UPDATE" and self.adopt(msg["epoch"], PLAYING):
            if self.zone_target is None or msg["stage"] > self.zone_target["stage"]:
                self.zone_target = msg
        elif kind == "PLAYER_ELIMINATED" and (self.adopt(msg["epoch"], PLAYING)
                                             or self.phase == RESULTS and msg["epoch"] == self.epoch - 1):
            self.notes.append((now, msg["player"], msg["cause"]))
        elif kind == "MATCH_END" and self.adopt(msg["epoch"], RESULTS):
            self.result = msg
        elif kind == "CHAT":
            self.chat.receive(msg, now)
        elif kind == "PONG":
            self.latency.pong(msg["ping"], now)
        elif kind == "SHUTDOWN":
            # Send the best-effort ACK above before leaving the session.
            self.error, self.status = "The server shut down.", "shutdown"

    def reconcile(self, state):
        if self.prediction is None:
            return
        own = next((p for p in state["p"] if p[0] == self.id), None)
        ack = next((row for row in state["ack"] if row[0] == self.id), None)
        if own is None or not own[5] & 1:
            self.prediction = None  # Eliminated players stop predicting and spectate.
        elif ack is not None:
            _, seq, dash_ms, push_x, push_y, push_ms = ack
            self.prediction.reconcile(own[1], own[2], own[4], bool(own[5] & 4), seq,
                                      dash_ms / 1000, (push_x, push_y, push_ms / 1000))

    def predicted_position(self, now):
        if self.prediction is None or self.phase != PLAYING:
            return None
        alpha = max(0.0, min(1.0, 1 - (self.next_input - now) * C.TICK_RATE))
        return self.prediction.position(now, alpha)

    @property
    def prediction_error(self):
        return self.prediction.average_correction if self.prediction is not None else None

    def control(self, kind, now, **fields):
        if self.status != "connected":
            return None
        self.error = ""
        return self.reliable.queue(kind, now, sign=self.sign, id=self.id, **fields)

    def ready(self, value, now):
        self.ready_rev += 1
        return self.control("READY", now, epoch=self.epoch, ready=value, rev=self.ready_rev)

    def keys_changed(self, keys, dash=False):
        self.keys = keys
        if dash and self.phase == PLAYING and self.state and any(
                p[0] == self.id and p[5] & 1 for p in self.state["p"]):
            self.dash_seq += 1

    def leave(self, now):
        if self.leaving is None:
            self.leaving = self.control("LEAVE", now)
            self.leave_deadline = now + 1.25

    @property
    def rates(self):
        return self.state["rates"] if self.state is not None else [0, 0]

    def say(self, text, now):
        text = text.strip()[:C.CHAT_MAX].strip()
        return self.control("CHAT", now, text=text) if text else None

    def update(self, now):
        self.chat.flush(now)
        if self.status == "connected":
            self.history.sample(now, self, self.phase == PLAYING and self.state is not None)
        if self.status == "connected" and self.leaving is None:
            if now >= self.next_ping:
                self.send(self.authenticated("PING", ping=self.latency.ping(now)), now)
                self.next_ping = now + C.PING_INTERVAL
            if self.phase == PLAYING and now >= self.next_input:
                if now - self.next_input > 0.25:
                    self.next_input = now  # After a stall, resume instead of bursting inputs.
                # One INPUT per local tick. The prediction moves by the same input at once.
                while now >= self.next_input:
                    self.input_seq += 1
                    self.send(self.authenticated("INPUT", epoch=self.epoch, seq=self.input_seq,
                                                 keys=self.keys, dash=self.dash_seq,
                                                 hist=list(self.sent_inputs)), now)
                    self.sent_inputs.appendleft([self.keys, self.dash_seq])
                    if self.prediction is not None:
                        self.prediction.step(self.input_seq, self.keys, self.dash_seq)
                    self.next_input += 1 / C.TICK_RATE
        super().update(now)
        if self.leaving and (self.leaving not in self.reliable.pending or now >= self.leave_deadline):
            self.status = "left"
