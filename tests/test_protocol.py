import unittest

from shared import config as C
from shared.protocol import CLIENT, SERVER, PacketError, decode, encode, packet


class ProtocolTests(unittest.TestCase):
    def test_join_unicode_and_direction(self):
        join = packet("HELLO", eid="f" * 24, name="立群", resume=None)
        self.assertEqual(decode(encode(join), CLIENT), join)
        with self.assertRaises(PacketError):
            decode(encode(join), SERVER)

    def test_unexpected_invalid_and_ambiguous_payloads(self):
        for data in (b"", b"\xff", b'{"v":1,"v":1,"t":"HEARTBEAT"}',
                     b'{"v":true,"t":"PING"}', b'["I am a list"]',
                     b"[" * 1100 + b"]", b"x" * 1201):
            with self.subTest(data=data[:25]), self.assertRaises(PacketError):
                decode(data, CLIENT)
        inputs = packet("INPUT", id=1, token="a" * 24, epoch=2, seq=1, keys=8, dash=0,
                        hist=[[8, 0], [0, 0]])
        decode(encode(inputs), CLIENT)
        for field, value in (("keys", True), ("keys", 32), ("seq", -1), ("x", 900), ("hp", 99),
                             ("hist", [[8, 0]] * 4), ("hist", [[32, 0]]), ("hist", [[8]])):
            with self.subTest(field=field), self.assertRaises(PacketError):
                decode(encode({**inputs, field: value}), CLIENT)

    def test_eight_players_with_max_width_snapshot_values(self):
        max_seq = 2**53 - 1
        msg = packet("STATE", epoch=max_seq, frame=max_seq, tick=max_seq,
                     time=3600000, left=3600000, zone=[999, 699, 300], stage=5, next=150000,
                     p=[[2**31 - i, 1000, 700, 100, 100, 7] for i in range(1, 9)],
                     ack=[[2**31 - i, max_seq] for i in range(1, 9)],
                     i=[[max_seq - i, 1, 1000, 700] for i in range(C.ITEM_LIMIT)],
                     rates=[1000, 1000])
        data = encode(msg)
        self.assertLess(len(data), C.MAX_DATAGRAM)
        self.assertEqual(decode(data, SERVER), msg)

    def test_unicode_names_fit_max_lobby(self):
        msg = packet("LOBBY_STATE", sync=22, phase=0, epoch=0, count=0, max=8, host=1,
                     players=[[i, "電" * 16, i % 8, True, True] for i in range(1, 9)])
        self.assertLess(len(encode(msg)), C.MAX_DATAGRAM)
        self.assertEqual(decode(encode(msg), SERVER), msg)
