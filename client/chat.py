"""In-order delivery of chat messages that arrive as reliable, possibly reordered events."""
from collections import deque

from shared import config as C


class ChatLog:
    """The server numbers every chat message once (n = 1, 2, 3, ...) for the whole room.

    Reliable events guarantee each message arrives (or gives up after RELIABLE_TIMEOUT), but a
    retried one can arrive after a later message. Messages after a gap are held back until the
    gap is filled, so everyone reads the conversation in the same order. A gap still open after
    the sender would have given up is skipped.
    """

    def __init__(self):
        self.expected = None  # next n to show
        self.held = {}  # n -> (time received, player id, name, text)
        self.lines = deque(maxlen=C.CHAT_HISTORY)  # (time shown, player id, name, text)
        self.reordered = self.skipped = 0

    def start(self, last):
        """WELCOME tells the newest n already sent before this session joined."""
        self.expected = last + 1
        for n in [n for n in self.held if n < self.expected]:
            del self.held[n]

    def receive(self, msg, now):
        n = msg["n"]
        if self.expected is None:
            self.expected = n
        if n < self.expected or n in self.held:
            return
        if n != self.expected:
            self.reordered += 1
        self.held[n] = now, msg["from"], msg["name"], msg["text"]
        self.flush(now)

    def flush(self, now):
        while True:
            while self.expected in self.held:
                _, pid, name, text = self.held.pop(self.expected)
                self.lines.append((now, pid, name, text))
                self.expected += 1
            if not self.held:
                return
            oldest = min(self.held)
            if now - self.held[oldest][0] < C.CHAT_GAP_WAIT:
                return
            self.skipped += oldest - self.expected
            self.expected = oldest
