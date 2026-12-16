"""Headless client transport. The graphical client and tests use this class."""
import socket
import time

from network.reliability import Reliability
from network.simulator import Simulator
from network.statistics import Statistics
from shared import config as C
from shared import crypto
from shared.protocol import RECONNECT_PENDING, SERVER, PacketError, decode, encode, packet


class UDPClient:
    def __init__(self, host, port, name, simulator=None):
        self.address = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_DGRAM)[0][4]
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("0.0.0.0", 0))
        self.socket.setblocking(False)
        self.name = name
        self.simulator = simulator or Simulator()
        self.reliable = Reliability()
        self.stats = Statistics()
        self.clock = 0.0
        self.id = self.token = None
        self.key = b""  # session key from the Diffie-Hellman exchange in HELLO/WELCOME
        self.dh_secret = None
        self.hello_id = None
        self.status = "idle"
        self.error = ""
        self.deadline = self.last_seen = self.next_heartbeat = 0

    def connect(self, now=None, resume=False):
        now = time.perf_counter() if now is None else now
        self.reliable.pending.clear()
        self.simulator.queue.clear()
        self.status, self.error = "connecting", ""
        self.deadline = now + C.CONNECT_TIMEOUT
        self.dh_secret, public = crypto.keypair()
        resume = resume and self.token is not None
        self.hello_id = self.reliable.queue(
            "HELLO", now, name=self.name, dh=public,
            resume=crypto.handle(self.token) if resume else None,
            proof=crypto.proof(self.token, public) if resume else None)

    def sign(self, message):
        return crypto.tag(self.key, message)

    def authenticated(self, kind, **fields):
        message = packet(kind, id=self.id, **fields)
        message["mac"] = self.sign(message)
        return message

    def _write(self, data):
        try:
            self.socket.sendto(data, self.address)
            self.stats.sent += 1
        except OSError as exc:
            self.error = str(exc)

    def send(self, message, now):
        self.simulator.submit(now, self._write, encode(message))

    def receive(self, data):
        now = self.clock
        self.stats.received += 1
        self.stats.bytes += len(data)
        try:
            msg = decode(data, SERVER)
        except PacketError:
            return
        kind = msg["t"]
        if kind == "STATE":
            self.stats.max_state_bytes = max(self.stats.max_state_bytes, len(data))
        if kind == "WELCOME":
            if msg["reply"] != self.hello_id or self.status not in ("connecting", "connected"):
                return
            self.key = crypto.session_key(self.dh_secret, msg["dh"])
            self.id, self.token = msg["id"], crypto.unseal(self.key, msg["seal"])
            self.welcome(msg)
            self.send(self.authenticated("ACK", ack=msg["eid"]), now)
            self.reliable.acknowledge(self.hello_id)
            self.last_seen = now
            self.status, self.error = "connected", ""
        elif kind == "ACK":
            # Keep retrying HELLO until WELCOME. A successful request alone lacks credentials.
            if msg["ack"] != self.hello_id:
                self.reliable.acknowledge(msg["ack"])
        elif kind == "ERROR":
            if self.status == "connecting" and msg["reply"] == self.hello_id:
                if msg["message"] == RECONNECT_PENDING:
                    self.error = msg["message"]
                    return
                self.status, self.error = "failed", msg["message"]
                self.reliable.pending.clear()
            elif self.status == "connected":
                self.last_seen, self.error = now, msg["message"]
        elif self.status == "connected":
            self.last_seen = now
            self.handle(msg, now)

    def handle(self, msg, now):
        pass

    def welcome(self, msg):
        pass

    def update(self, now=None):
        now = time.perf_counter() if now is None else now
        self.clock = now
        if self.status == "connecting" and now >= self.deadline:
            self.status, self.error = "failed", "Connection timed out. Check the server IP and UDP port."
            self.reliable.pending.clear()
        if self.status == "connected" and now - self.last_seen >= C.CONNECTION_TIMEOUT:
            self.status, self.error = "lost", "Server connection lost."
        if self.status in ("connecting", "connected"):
            self.reliable.pump(now, lambda msg: self.send(msg, now))
            if self.status == "connected" and now >= self.next_heartbeat:
                self.send(self.authenticated("HEARTBEAT"), now)
                self.next_heartbeat = now + C.HEARTBEAT_INTERVAL
        self.simulator.pump(now)
        for _ in range(C.RECEIVE_BUDGET):
            try:
                data, address = self.socket.recvfrom(C.MAX_DATAGRAM + 1)
            except BlockingIOError:
                break
            except OSError as exc:
                if getattr(exc, "winerror", None) in (10040, 10054):
                    continue
                raise
            if address == self.address:
                self.simulator.submit(now, self.receive, data)
        self.simulator.pump(now)

    def close(self):
        self.socket.close()
