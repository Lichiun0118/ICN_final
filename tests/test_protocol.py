import unittest

from shared import config as C
from shared import crypto
from shared.protocol import CLIENT, SERVER, PacketError, decode, encode, packet


class ProtocolTests(unittest.TestCase):
    def test_join_unicode_and_direction(self):
        _, public = crypto.keypair()
        join = packet("HELLO", eid="f" * 24, name="立群", resume=None, proof=None, dh=public)
        self.assertEqual(decode(encode(join), CLIENT), join)
        self.assertLess(len(encode(join)), C.MAX_DATAGRAM)
        with self.assertRaises(PacketError):
            decode(encode(join), SERVER)
        for value in ("0", "1", format(crypto.P - 1, "x"), "0" + public[1:], public.upper(), "g"):
            with self.subTest(dh=value[:8]), self.assertRaises(PacketError):
                decode(encode({**join, "dh": value}), CLIENT)

    def test_session_key_seal_and_tags(self):
        client_secret, client_public = crypto.keypair()
        server_secret, server_public = crypto.keypair()
        key = crypto.session_key(client_secret, server_public)
        self.assertEqual(key, crypto.session_key(server_secret, client_public))
        token = "0123456789abcdef01234567"
        sealed = crypto.seal(key, token)
        self.assertNotEqual(sealed, token)
        self.assertEqual(crypto.unseal(key, sealed), token)
        message = packet("PING", id=3, ping=7)
        message["mac"] = crypto.tag(key, message)
        self.assertTrue(crypto.verify(key, message))
        self.assertEqual(decode(encode(message), CLIENT), message)
        for change in ({"ping": 8}, {"id": 4}, {"mac": "0" * 32}):
            self.assertFalse(crypto.verify(key, {**message, **change}))
        self.assertFalse(crypto.verify(b"other" * 7, message))
        self.assertFalse(crypto.verify(b"", message))
        # A resume proof is tied to the handshake value it was made for.
        self.assertNotEqual(crypto.proof(token, client_public), crypto.proof(token, server_public))

    def test_unexpected_invalid_and_ambiguous_payloads(self):
        for data in (b"", b"\xff", b'{"v":1,"v":1,"t":"HEARTBEAT"}',
                     b'{"v":true,"t":"PING"}', b'["I am a list"]',
                     b"[" * 1100 + b"]", b"x" * 1201):
            with self.subTest(data=data[:25]), self.assertRaises(PacketError):
                decode(data, CLIENT)
        inputs = packet("INPUT", id=1, mac="a" * 32, epoch=2, seq=1, keys=8, dash=0,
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
                     p=[[2**31 - i, 1000, 700, 100, 100, 15] for i in range(1, 9)],
                     ack=[[2**31 - i, max_seq, 1000, -C.KNOCK_SPEED, -C.KNOCK_SPEED, 1000]
                          for i in range(1, 9)],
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
