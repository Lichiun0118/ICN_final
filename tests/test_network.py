from math import hypot
import unittest

from client.game_client import GameClient
from client.interpolation import Interpolation
from network.reliability import Reliability
from network.simulator import Simulator
from network.statistics import SnapshotStats
from server.session import GameServer
from shared import config as C
from shared.models import DOWN, LEFT, RIGHT, UP
from shared.protocol import COUNTDOWN, LOBBY, PLAYING, RESULTS, encode
from tests.support import DatagramPipe


class WireTests(unittest.TestCase):
    def setUp(self):
        self.server = GameServer("127.0.0.1", 0, C.Rules(duration=8), seed=11)
        self.pipe = DatagramPipe()
        self.server.socket.close()
        self.server.socket = self.pipe.endpoint(self.server.address)
        self.addCleanup(self.server.close)
        self.clients = []
        self.now = 100.0

    def add_client(self, simulated=False, name=None):
        index = len(self.clients)
        sim = Simulator(simulated, 100, 10, True, seed=342 + index)
        client = GameClient(*self.server.address, name or f"Player {index + 1}", simulator=sim)
        client.socket.close()
        client.socket = self.pipe.endpoint(("127.0.0.1", 32000 + index))
        self.clients.append(client)
        self.addCleanup(client.close)
        client.connect(self.now)
        return client

    def pump(self, seconds, predicate=None, active=None):
        active = self.clients if active is None else active
        for _ in range(round(seconds * 100)):
            self.now += 0.01
            self.server.step(self.now)
            for c in active:
                c.update(self.now)
            if predicate is not None and predicate():
                return
        if predicate is not None:
            self.fail(f"Condition did not arrive: statuses={[c.status for c in active]}, "
                      f"phase={self.server.phase}, client phases={[c.phase for c in active]}")

    def room(self, count, simulated=False):
        for _ in range(count):
            self.add_client(simulated)
        clients = self.clients
        self.pump(5, lambda: all(c.status == "connected" and len(c.lobby) == count for c in clients))
        self.assertEqual(len({c.id for c in clients}), count)
        return next(c for c in clients if c.id == c.host)

    def start(self, host):
        for c in self.clients:
            c.ready(True, self.now)
        self.pump(5, lambda: all(all(p[3] for p in c.lobby) for c in self.clients))
        host.control("START_REQUEST", self.now, epoch=host.epoch)
        self.pump(6, lambda: all(c.phase == PLAYING and c.state for c in self.clients))

    def test_eight_clients_through_loss_reorder_reopen_and_replay(self):
        def drop_first_matching(data, source, target):
            for kind in ("WELCOME", "MATCH_START", "MATCH_END"):
                if kind not in drops and f'"t":"{kind}"'.encode() in data:
                    drops.add(kind)
                    return True
            return False

        drops = set()
        self.pipe.drop = drop_first_matching
        self.server.rules = C.Rules(duration=12)
        host = self.room(8, simulated=True)
        self.start(host)
        original_epoch = host.epoch
        original = next(p for p in host.state["p"] if p[0] == host.id)
        host.keys_changed(LEFT | UP)
        self.pump(1.7)
        host.keys_changed(0)
        moved = next(p for p in host.state["p"] if p[0] == host.id)
        self.assertGreater(hypot(moved[1] - original[1], moved[2] - original[2]), 40)
        other = next(c for c in self.clients if c is not host)
        self.assertNotEqual(next(p for p in other.state["p"] if p[0] == host.id)[1:3], original[1:3])
        self.assertGreater(host.latency.average, 180)
        self.assertGreater(host.simulator.dropped, 0)
        self.assertGreater(sum(c.stats.snapshots.out_of_order for c in self.clients), 0)
        self.assertLess(max(c.stats.max_state_bytes for c in self.clients), 1200)
        self.pump(16, lambda: all(c.result for c in self.clients))
        result = host.result["winners"], host.result["ranks"]
        self.assertEqual(drops, {"WELCOME", "MATCH_START", "MATCH_END"})
        self.assertTrue(all((c.result["winners"], c.result["ranks"]) == result for c in self.clients))
        host.control("RETURN_LOBBY", self.now, epoch=host.epoch)
        self.pump(5, lambda: all(c.phase == LOBBY and not any(p[3] for p in c.lobby) for c in self.clients))
        self.start(host)
        self.assertGreater(host.epoch, original_epoch)
        self.assertIsNone(host.result)

    def test_prediction_tracks_server_through_delay_and_loss(self):
        host = self.room(2, simulated=True)
        self.start(host)
        self.pump(1, lambda: host.prediction is not None and host.prediction.body is not None)
        plan = (RIGHT, DOWN, LEFT | UP, RIGHT | DOWN)
        for keys in plan:
            host.keys_changed(keys)
            self.pump(0.8)
        host.keys_changed(0)
        self.pump(1.5)
        server = self.server.players.members[host.id]
        body = host.prediction.body
        # Once input stops, prediction and authority agree to within the snapshot rounding.
        self.assertLess(hypot(body.x - server.x, body.y - server.y), 1.5)
        self.assertIsNotNone(host.prediction_error)
        self.assertLess(host.prediction_error, C.PREDICTION_SNAP)

    def test_invalid_input_is_ignored_and_ready_revision_is_ordered(self):
        host = self.room(2)
        other = next(c for c in self.clients if c is not host)
        host.ready(True, self.now)
        self.pump(0.2)
        other.control("START_REQUEST", self.now, epoch=other.epoch)
        self.pump(0.3)
        self.assertEqual(self.server.phase, LOBBY)
        self.assertIn("host", other.error)
        other.control("READY", self.now, epoch=other.epoch, ready=True, rev=100)
        other.control("READY", self.now, epoch=other.epoch, ready=False, rev=99)
        self.pump(0.4)
        self.assertTrue(self.server.players.members[other.id].ready)
        host.control("START_REQUEST", self.now, epoch=host.epoch)
        self.pump(0.3)
        self.assertEqual(self.server.phase, COUNTDOWN)
        self.pump(5, lambda: host.phase == PLAYING and host.state is not None)
        player = self.server.players.members[host.id]
        auth = dict(epoch=host.epoch, seq=9999, keys=RIGHT, dash=0, hist=[])
        forged = host.authenticated("INPUT", **auth)
        forged["mac"] = "0" * 32  # a datagram without the session key's tag is ignored
        host.socket.sendto(encode(forged), self.server.address)
        tampered = host.authenticated("INPUT", **auth)
        tampered["keys"] = LEFT  # changed after signing
        host.socket.sendto(encode(tampered), self.server.address)
        host.socket.sendto(b"{not json", self.server.address)
        host.socket.sendto(b"x" * 1600, self.server.address)
        host.socket.sendto(encode(host.authenticated("INPUT", **auth, hp=500)), self.server.address)
        self.pump(0.1)
        self.assertLess(player.input_seq, 9999)
        host.socket.sendto(encode(host.authenticated("INPUT", **auth)), self.server.address)
        host.socket.sendto(encode(host.authenticated("INPUT", **{**auth, "seq": 9998, "keys": LEFT})),
                           self.server.address)
        self.pump(0.1)
        self.assertEqual((player.input_seq, player.keys), (9999, RIGHT))

    def test_four_clients_timeout_resume_new_endpoint_and_graceful_departure(self):
        self.server.rules = C.Rules(duration=60, damage=0)
        host = self.room(4)
        other = next(c for c in self.clients if c is not host)
        self.start(host)
        original_id, token = other.id, other.token
        original = self.server.players.members[original_id]
        left = [c for c in self.clients if c is not other]
        self.pump(C.CONNECTION_TIMEOUT + 0.2, active=left)
        self.assertFalse(original.connected)
        other.socket.close()
        other.socket = self.pipe.endpoint(("127.0.0.1", 34201))
        other.connect(self.now, resume=True)
        self.pump(2, lambda: other.status == "connected" and original.connected)
        self.assertEqual((other.id, other.token), (original_id, token))
        self.assertIs(self.server.players.members[original_id], original)
        self.assertEqual(original.hp, C.MAX_HP)
        rejected = self.add_client()
        self.pump(2, lambda: rejected.status == "failed")
        self.assertIn("in progress", rejected.error)
        host.leave(self.now)
        self.pump(2, lambda: host.status == "left")
        self.assertNotIn(host.id, self.server.players.members)
        self.pump(1, lambda: other.host != host.id)
        self.pump(C.CONNECTION_TIMEOUT + C.RECONNECT_WINDOW + 0.4, active=[
            c for c in left if c is not host
        ])
        self.assertNotIn(original_id, self.server.players.members)
        self.assertFalse(original.alive)

    def test_server_shutdown_notification(self):
        host = self.room(2)
        self.server.close()
        host.update(self.now)
        self.assertEqual(host.status, "shutdown")

    def test_reopened_client_waits_until_previous_endpoint_times_out(self):
        host = self.room(2)
        other = next(c for c in self.clients if c is not host)
        reopened = self.add_client(name=other.name)
        reopened.token = other.token
        reopened.connect(self.now, resume=True)
        self.pump(0.4)
        self.assertEqual(reopened.status, "connecting")
        self.assertIn("previous UDP endpoint", reopened.error)
        self.pump(C.CONNECTION_TIMEOUT + 1, lambda: reopened.status == "connected",
                  active=[host, reopened])
        self.assertEqual(reopened.id, other.id)
        self.assertEqual(len(self.server.players.members), 2)


class NetworkUnitTests(unittest.TestCase):
    def test_ack_retry_and_idempotence(self):
        sender, receiver = Reliability(), Reliability()
        sent = []
        key = sender.queue("LEAVE", 10, id=1, token="a" * 24)
        sender.pump(10, sent.append)
        self.assertTrue(receiver.first(key, 10))
        sender.pump(10.26, sent.append)
        self.assertEqual(sent[0], sent[1])
        self.assertEqual(sender.retries, 1)
        self.assertFalse(receiver.first(key, 10.26))
        self.assertTrue(sender.acknowledge(key))
        sender.pump(12, sent.append)
        self.assertEqual(len(sent), 2)

    def test_loss_estimator_corrects_late_frames_without_applying_them(self):
        stats = SnapshotStats()
        self.assertTrue(stats.observe(30))
        self.assertTrue(stats.observe(32))
        self.assertAlmostEqual(stats.loss, 100 / 3)
        self.assertFalse(stats.observe(31))
        self.assertFalse(stats.observe(32))
        self.assertEqual(stats.loss, 0)
        self.assertEqual(stats.out_of_order, 2)

    def test_adaptive_interpolation_follows_delivery_jitter(self):
        interp = Interpolation(adaptive=True)
        now = 10.0
        for tick in range(200):  # steady 20 Hz delivery: one interval plus margin is enough
            interp.push({"time": tick * 50, "p": [], "zone": [0, 0, 0]}, now + tick * 0.05)
            interp.sample(now + tick * 0.05 + 0.02)
        self.assertAlmostEqual(interp.delay, 0.055, delta=0.003)  # 50 ms interval + 5 ms margin
        self.assertEqual(interp.starved, 0)
        # Every third snapshot now arrives 40 ms late: the delay rises to cover it.
        for tick in range(200, 300):
            late = 0.04 if tick % 3 == 0 else 0.0
            interp.push({"time": tick * 50, "p": [], "zone": [0, 0, 0]}, now + tick * 0.05 + late)
            interp.sample(now + tick * 0.05 + late + 0.02)
        self.assertAlmostEqual(interp.delay, 0.095, delta=0.003)  # + 40 ms lateness
        fixed = Interpolation(adaptive=False)
        fixed.push({"time": 0, "p": [], "zone": [0, 0, 0]}, 10)
        fixed.sample(11)
        self.assertEqual(fixed.delay, C.INTERPOLATION_DELAY)

    def test_interpolation_and_nonblocking_delay(self):
        interp = Interpolation()
        interp.push({"time": 0, "p": [[1, 0, 0, 100]], "zone": [100, 100, 200]}, 10.0)
        interp.push({"time": 100, "p": [[1, 20, 0, 100]], "zone": [120, 100, 180]}, 10.1)
        middle = interp.sample(10.05 + C.INTERPOLATION_DELAY)
        self.assertAlmostEqual(middle["p"][0][1], 10)
        self.assertAlmostEqual(middle["zone"][2], 190)
        self.assertEqual(interp.sample(20)["p"][0][1], 20)
        # Only the last sample ran past the newest snapshot, so the drawing held still once.
        self.assertEqual((interp.samples, interp.starved), (2, 1))
        self.assertAlmostEqual(interp.starved_pct, 50)
        sim = Simulator(True, 100, 0)
        received = []
        sim.submit(10, received.append, "message")
        sim.pump(10.09)
        self.assertEqual(received, [])
        sim.pump(10.1)
        self.assertEqual(received, ["message"])
