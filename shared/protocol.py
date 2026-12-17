"""Versioned JSON datagrams. Exact field sets prevent ambiguous messages."""
import json
import re

from shared import config as C
from shared.crypto import TAG_HEX, valid_public

VERSION = 3
CLIENT_EVENTS = {"HELLO", "READY", "START_REQUEST", "LEAVE", "RETURN_LOBBY", "CHAT"}
SERVER_EVENTS = {"WELCOME", "MATCH_START", "ZONE_UPDATE", "PLAYER_ELIMINATED",
                 "MATCH_END", "SHUTDOWN", "CHAT"}

LOBBY, COUNTDOWN, PLAYING, RESULTS = range(4)
RECONNECT_EXPIRED = "Reconnect window expired or session was closed."
RECONNECT_PENDING = "Waiting for the previous UDP endpoint to time out."


class PacketError(ValueError):
    pass


def integer(low, high):
    return lambda value: type(value) is int and low <= value <= high


def choice(*values):
    return lambda value: type(value) is str and value in values


def boolean(value):
    return type(value) is bool


def nullable(check):
    return lambda value: value is None or check(value)


def row(*checks):
    return lambda value: (type(value) is list and len(value) == len(checks)
                          and all(check(item) for check, item in zip(checks, value)))


def rows(check, limit):
    return lambda value: (type(value) is list and len(value) <= limit
                          and all(check(item) for item in value))


def number(low, high):
    return lambda value: type(value) in (int, float) and low <= value <= high


def name(value):
    # Printable Unicode is welcome. Byte limits also protect the MTU budget.
    return (type(value) is str and 1 <= len(value) <= C.MAX_NAME
            and value == value.strip() and value.isprintable()
            and len(value.encode("utf-8", errors="surrogatepass")) <= C.MAX_NAME * 3
            and not any(0xD800 <= ord(char) <= 0xDFFF for char in value))


def chat_text(value):
    return (type(value) is str and 1 <= len(value) <= C.CHAT_MAX and value == value.strip()
            and value.isprintable() and not any(0xD800 <= ord(char) <= 0xDFFF for char in value)
            and len(value.encode("utf-8")) <= C.CHAT_MAX * 3)


def ident(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{24}", value) is not None


def tag_hex(value):
    return type(value) is str and re.fullmatch(f"[0-9a-f]{{{TAG_HEX}}}", value) is not None


def message_text(value):
    return (type(value) is str and 1 <= len(value) <= 120 and value.isascii()
            and value.isprintable())


seq = integer(0, 2**53 - 1)
pid = integer(1, 2**31 - 1)
color = integer(0, len(C.COLORS) - 1)
phase = integer(0, 3)
hp = integer(0, C.MAX_HP)
stamina = integer(0, C.MAX_STAMINA)
ms = integer(0, 3_600_000)
x = integer(0, C.MAP_WIDTH)
y = integer(0, C.MAP_HEIGHT)
zone = row(x, y, integer(0, C.MAP_HEIGHT // 2))
stage = integer(0, len(C.ZONE_STAGES) - 1)
cause = choice("zone", "left", "timeout")
player_row = row(pid, x, y, hp, stamina, integer(0, 63))
item_row = row(seq, integer(0, 3), x, y)
push = integer(-C.KNOCK_SPEED, C.KNOCK_SPEED)
# [id, applied INPUT seq, dash ms left, knockback x px/s, y px/s, knockback ms left]
ack_row = row(pid, seq, integer(0, 1000), push, push, integer(0, 1000))
result_row = row(pid, integer(1, C.MAX_PLAYERS), ms, hp)

# After WELCOME every client datagram carries an HMAC of its fields under the session key.
AUTH = {"id": pid, "mac": tag_hex}
CLIENT = {
    "HELLO": {"eid": ident, "name": name, "resume": nullable(ident), "proof": nullable(tag_hex),
              "dh": valid_public},
    "ACK": {**AUTH, "ack": ident},
    "READY": {**AUTH, "eid": ident, "epoch": seq, "rev": seq, "ready": boolean},
    "START_REQUEST": {**AUTH, "eid": ident, "epoch": seq},
    "RETURN_LOBBY": {**AUTH, "eid": ident, "epoch": seq},
    "INPUT": {**AUTH, "epoch": seq, "seq": seq, "keys": integer(0, 31), "dash": seq,
              "hist": rows(row(integer(0, 31), seq), C.INPUT_REDUNDANCY)},
    "PING": {**AUTH, "ping": seq},
    "HEARTBEAT": AUTH,
    "LEAVE": {**AUTH, "eid": ident},
    "CHAT": {**AUTH, "eid": ident, "text": chat_text},
}
SERVER = {
    "WELCOME": {"id": pid, "eid": ident, "reply": ident, "input_seq": seq,
                "dash": seq, "ready_rev": seq, "chat": seq, "dh": valid_public, "seal": ident},
    "ACK": {"ack": ident},
    "LOBBY_STATE": {"sync": seq, "epoch": seq, "phase": phase, "count": ms,
                    "max": integer(C.MIN_PLAYERS, C.MAX_PLAYERS),
                    "host": nullable(pid),
                    "players": rows(row(pid, name, color, boolean, boolean), C.MAX_PLAYERS)},
    "MATCH_START": {"eid": ident, "epoch": seq, "duration": ms, "speed": number(1, 1400)},
    "STATE": {"epoch": seq, "tick": seq, "frame": seq, "time": ms, "left": ms,
              "zone": zone, "stage": stage, "next": ms,
              "p": rows(player_row, C.MAX_PLAYERS), "ack": rows(ack_row, C.MAX_PLAYERS),
              "i": rows(item_row, C.ITEM_LIMIT),
              "rates": row(integer(0, 1000), integer(0, 1000))},
    "ZONE_UPDATE": {"eid": ident, "epoch": seq, "stage": stage, "target": zone, "end": ms},
    "PLAYER_ELIMINATED": {"eid": ident, "epoch": seq, "player": pid, "cause": cause},
    "MATCH_END": {"eid": ident, "epoch": seq, "winners": rows(pid, C.MAX_PLAYERS),
                  "ranks": rows(result_row, C.MAX_PLAYERS)},
    "PONG": {"ping": seq},
    "ERROR": {"reply": nullable(ident), "message": message_text},
    "SHUTDOWN": {"eid": ident},
    "CHAT": {"eid": ident, "n": seq, "from": pid, "name": name, "text": chat_text},
}


def packet(kind, **fields):
    return {"v": VERSION, "t": kind, **fields}


def encode(message):
    result = json.dumps(message, ensure_ascii=False, allow_nan=False,
                        separators=(",", ":")).encode("utf-8")
    if len(result) > C.MAX_DATAGRAM:
        raise PacketError("datagram too large")
    return result


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PacketError("duplicate field")
        result[key] = value
    return result


def decode(data, schema):
    if not 0 < len(data) <= C.MAX_DATAGRAM:
        raise PacketError("invalid datagram length")
    try:
        message = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (ValueError, RecursionError) as exc:
        raise PacketError("invalid JSON") from exc
    if (type(message) is not dict or type(message.get("v")) is not int
            or message["v"] != VERSION or type(message.get("t")) is not str):
        raise PacketError("invalid protocol envelope")
    rules = schema.get(message["t"])
    if rules is None or message.keys() != rules.keys() | {"v", "t"}:
        raise PacketError("unknown type or invalid fields")
    for key, rule in rules.items():
        if not rule(message[key]):
            raise PacketError(f"invalid field {key}")
    return message
