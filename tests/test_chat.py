import unittest

from client.chat import ChatLog
from shared import config as C
from shared.protocol import CLIENT, PacketError, decode, encode, packet
from tests import test_network


def chat(n, text):
    return {"n": n, "from": 1, "name": "Alice", "text": text}


class ChatLogTests(unittest.TestCase):
    def test_held_until_the_gap_is_filled(self):
        log = ChatLog()
        log.start(0)
        log.receive(chat(2, "second"), 10)
        log.receive(chat(3, "third"), 10.1)
        self.assertEqual(list(log.lines), [])
        log.receive(chat(1, "first"), 10.2)
        self.assertEqual([line[3] for line in log.lines], ["first", "second", "third"])
        log.receive(chat(2, "second"), 10.3)  # a late duplicate changes nothing
        self.assertEqual((len(log.lines), log.reordered), (3, 2))

    def test_a_gap_the_sender_gave_up_on_is_skipped(self):
        log = ChatLog()
        log.start(4)
        log.receive(chat(3, "before this session"), 1)
        log.receive(chat(6, "after a lost one"), 1)
        log.flush(1 + C.CHAT_GAP_WAIT - 0.01)
        self.assertEqual(list(log.lines), [])
        log.flush(1 + C.CHAT_GAP_WAIT)
        self.assertEqual([line[3] for line in log.lines], ["after a lost one"])
        self.assertEqual(log.skipped, 1)

    def test_text_rules(self):
        message = packet("CHAT", id=1, mac="a" * 32, eid="b" * 24, text="大家好 gl hf")
        decode(encode(message), CLIENT)
        for text in ("", " padded", "x" * (C.CHAT_MAX + 1), "line\nbreak", "\x07"):
            with self.subTest(text=text[:10]), self.assertRaises(PacketError):
                decode(encode({**message, "text": text}), CLIENT)


class ChatWireTests(unittest.TestCase):
    # Borrow the wire harness only, so test_network's own tests do not run twice.
    setUp, add_client, pump, room = (
        test_network.WireTests.setUp, test_network.WireTests.add_client,
        test_network.WireTests.pump, test_network.WireTests.room)

    def test_everyone_reads_the_same_order_on_a_bad_network(self):
        host = self.room(3, simulated=True)  # 100 ms delay, 10% loss, reordering
        said = []
        for round_ in range(4):
            for c in self.clients:
                text = f"{c.name} #{round_}"
                c.say(text, self.now)
                said.append(text)
                self.pump(0.05)
            self.pump(1.6)  # stay under the rate limit
        self.pump(8)
        transcripts = [[line[3] for line in c.chat.lines] for c in self.clients]
        self.assertEqual(sorted(transcripts[0]), sorted(said))
        self.assertEqual(transcripts[0], transcripts[1])
        self.assertEqual(transcripts[0], transcripts[2])
        self.assertEqual(sum(c.chat.skipped for c in self.clients), 0)
        self.assertGreater(sum(c.chat.reordered for c in self.clients), 0)  # order was restored
        self.assertTrue(any(c.reliable.retries for c in self.clients) or host.reliable.retries)

    def test_flooding_is_limited(self):
        self.room(2)
        talker, listener = self.clients
        for index in range(6):
            talker.say(f"spam {index}", self.now)
        self.pump(0.5)
        self.assertEqual(len(listener.chat.lines), C.CHAT_BURST)
        self.assertEqual(talker.error, "You are sending messages too fast.")
        self.pump(C.CHAT_INTERVAL + 0.1)
        talker.say("later", self.now)
        self.pump(0.3)
        self.assertEqual(listener.chat.lines[-1][3], "later")

    def test_late_joiner_starts_after_earlier_messages(self):
        self.room(2)
        self.clients[0].say("before you came", self.now)
        self.pump(0.3)
        late = self.add_client(name="Late")
        self.pump(1, lambda: late.status == "connected")
        self.clients[0].say("welcome", self.now)
        self.pump(0.3)
        self.assertEqual([line[3] for line in late.chat.lines], ["welcome"])


if __name__ == "__main__":
    unittest.main()
