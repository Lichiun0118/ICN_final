"""Non-blocking UDP transport and session dispatch."""
import logging
import select
import socket
import time

from shared import config as C
from shared import crypto
from shared.protocol import CLIENT, PacketError, decode, encode, packet
from server.player_manager import Players

LOG = logging.getLogger("lastzone.server")


class UDPServer:
    def __init__(self, host=C.HOST, port=C.PORT, rules=None):
        self.rules = rules or C.Rules()
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.socket.bind((host, port))
        except OSError:
            self.socket.close()  # e.g. the port is taken; do not leak the socket
            raise
        self.socket.setblocking(False)
        self.address = self.socket.getsockname()
        self.players = Players()
        self.limits = {}
        self.next_cleanup = 0.0
        self.hello_cache = {}
        self.leave_acks = {}
        self.closed = False

    def send(self, message, address):
        try:
            self.socket.sendto(encode(message), address)
        except OSError as exc:
            LOG.debug("send to %s: %s", address, exc)

    def error(self, address, message, reply=None):
        self.send(packet("ERROR", reply=reply, message=message), address)

    def allow(self, address, now):
        # One bucket per endpoint, including clients sharing the same LAN/NAT IP.
        stamp, balance = self.limits.get(address, (now, C.RATE_BURST))
        balance = min(C.RATE_BURST, balance + (now - stamp) * C.RATE_PER_PEER)
        if len(self.limits) >= 2048 and address not in self.limits:
            return False
        self.limits[address] = now, max(0, balance - 1)
        return balance >= 1

    def accept_new(self):
        return True

    def joined(self, player, now):
        pass

    def hello(self, msg, address, now):
        key = address, msg["eid"]
        cached = self.hello_cache.get(key)
        if cached is not None and now < cached[2]:
            player, welcome, _ = cached
            if (self.players.members.get(player.id) is player and player.address == address
                    and player.connected):
                self.send(packet("ACK", ack=msg["eid"]), address)
                self.send(welcome, address)
            return
        if len(self.hello_cache) >= 2048:
            return
        try:
            if msg["resume"] is not None:
                player = self.players.resume(msg["resume"], msg["proof"], msg["dh"], address, now)
            elif self.accept_new():
                player = self.players.add(msg["name"], address, now, self.rules.max_players)
            else:
                raise ValueError("A match is in progress. Wait for the next lobby.")
        except ValueError as exc:
            self.error(address, str(exc), msg["eid"])
            return
        for pending_id, pending in list(player.reliable.pending.items()):
            if pending.message["t"] == "WELCOME":
                player.reliable.acknowledge(pending_id)
        secret, public = crypto.keypair()
        player.key = crypto.session_key(secret, msg["dh"])
        eid = player.reliable.queue("WELCOME", now, id=player.id, dh=public,
                                    seal=crypto.seal(player.key, player.token),
                                    reply=msg["eid"], input_seq=max(0, player.input_seq),
                                    dash=player.dash_seq, ready_rev=max(0, player.ready_rev),
                                    chat=self.chat_seq)
        welcome = player.reliable.pending[eid].message
        self.hello_cache[key] = player, welcome, now + C.RELIABLE_TIMEOUT * 3
        self.send(packet("ACK", ack=msg["eid"]), address)
        LOG.info("%s (%s) at %s", "Joined" if msg["resume"] is None else "Resumed",
                 player.id, address)
        self.joined(player, now)

    def dispatch(self, msg, address, now):
        if msg["t"] == "HELLO":
            self.hello(msg, address, now)
            return
        player = self.players.addresses.get(address)
        left = self.leave_acks.get(address)
        if (msg["t"] == "LEAVE" and left is not None and now < left[2]
                and msg["id"] == left[0] and crypto.verify(left[1], msg)):
            self.send(packet("ACK", ack=msg["eid"]), address)
            return
        if player is None or player.id != msg["id"] or not crypto.verify(player.key, msg):
            return
        if msg["t"] == "ACK":
            player.reliable.acknowledge(msg["ack"])
            if player.connected:
                player.last_seen = now
            return
        if "eid" in msg:
            self.send(packet("ACK", ack=msg["eid"]), address)
            if not player.reliable.first(msg["eid"], now):
                return
        if not player.connected:
            return
        player.last_seen = now
        if msg["t"] == "PING":
            self.send(packet("PONG", ping=msg["ping"]), address)
        elif msg["t"] != "HEARTBEAT":
            self.command(player, msg, now)

    def command(self, player, msg, now):
        if msg["t"] == "LEAVE":
            player.disconnected, player.voluntary = now, True

    def receive(self, now):
        for _ in range(C.RECEIVE_BUDGET):
            try:
                data, address = self.socket.recvfrom(C.MAX_DATAGRAM + 1)
            except BlockingIOError:
                break
            except OSError as exc:
                # Winsock reports an oversized datagram or an ICMP response here.
                if getattr(exc, "winerror", None) in (10040, 10054):
                    continue
                raise
            if not self.allow(address, now):
                continue
            try:
                self.dispatch(decode(data, CLIENT), address, now)
            except PacketError as exc:
                LOG.debug("Ignored datagram from %s: %s", address, exc)

    def update(self, now):
        for player in self.players.members.values():
            if player.connected:
                player.reliable.pump(now, lambda msg: self.send(msg, player.address))

    def step(self, now):
        self.receive(now)
        self.update(now)
        if now >= self.next_cleanup:
            self.next_cleanup = now + 3
            self.limits = {addr: entry for addr, entry in self.limits.items() if now - entry[0] < 12}
            self.hello_cache = {key: entry for key, entry in self.hello_cache.items()
                                if now < entry[2]}
            self.leave_acks = {addr: entry for addr, entry in self.leave_acks.items()
                               if now < entry[2]}

    def serve(self):
        LOG.info("UDP listening on %s:%d", *self.address)
        try:
            while not self.closed:
                select.select([self.socket], [], [], 0.005)
                # perf_counter: monotonic() only ticks every 15.6 ms on Windows before 3.13.
                self.step(time.perf_counter())
        finally:
            self.close()

    def close(self):
        if not self.closed:
            self.closed = True
            self.socket.close()
