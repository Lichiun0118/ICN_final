"""Session keys and packet authentication, using only the standard library.

HELLO and WELCOME carry Diffie-Hellman public values (RFC 3526 group 14, 2048 bit), so
both ends derive the same session key without sending it. The player token then travels
only encrypted under that key, and every client datagram after WELCOME carries an
HMAC-SHA256 tag instead of the token. Someone who only listens on the network can no
longer act as a player. The exchange is unauthenticated, so an attacker who can rewrite
traffic during the handshake (man in the middle) is not stopped; this fits a classroom LAN.
"""
import hashlib
import hmac
import json
import secrets

# RFC 3526, 2048-bit MODP group 14; generator 2.
P = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A0879"
    "8E3404DDEF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B"
    "0BFF5CB6F406B7EDEE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA4836"
    "1C55D39A69163FA8FD24CF5F83655D23DCA3AD961C62F356208552BB9ED529077096966D670C354E4ABC9804"
    "F1746C08CA18217C32905E462E36CE3BE39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF6"
    "955817183995497CEA956AE515D2261898FA051015728E5A8AACAA68FFFFFFFFFFFFFFFF", 16)
G = 2
PUBLIC_HEX = 512  # characters of a public value
TAG_HEX = 32  # 128-bit HMAC tags


def keypair():
    secret = secrets.randbits(256) | 1 << 255  # 256-bit exponent, as RFC 3526 suggests
    return secret, format(pow(G, secret, P), "x")


def valid_public(value):
    if type(value) is not str or not 1 <= len(value) <= PUBLIC_HEX:
        return False
    try:
        number = int(value, 16)
    except ValueError:
        return False
    return value == format(number, "x") and 2 <= number <= P - 2


def session_key(secret, peer_public):
    shared = pow(int(peer_public, 16), secret, P)
    return hashlib.sha256(b"lastzone-session" + shared.to_bytes(256, "big")).digest()


def canonical(message):
    body = {key: value for key, value in message.items() if key != "mac"}
    return json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def tag(key, message):
    return hmac.new(key, canonical(message), hashlib.sha256).hexdigest()[:TAG_HEX]


def verify(key, message):
    return bool(key) and hmac.compare_digest(tag(key, message), message.get("mac", ""))


def _pad(key, label, length):
    return hashlib.sha256(key + label).digest()[:length]


def seal(key, token):
    """Encrypt the 12-byte token for WELCOME (one-time pad from the session key)."""
    raw = bytes.fromhex(token)
    return bytes(a ^ b for a, b in zip(raw, _pad(key, b"token", len(raw)))).hex()


unseal = seal  # XOR is its own inverse


def handle(token):
    """Public name for a token, so a resume request does not reveal the token."""
    return hashlib.sha256(b"lastzone-handle" + bytes.fromhex(token)).hexdigest()[:24]


def proof(token, public):
    """Shows the client knows the token, bound to this handshake's DH value."""
    return hmac.new(bytes.fromhex(token), public.encode("ascii"), hashlib.sha256).hexdigest()[:TAG_HEX]
