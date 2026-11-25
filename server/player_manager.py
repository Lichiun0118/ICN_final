from itertools import count

from network.reliability import event_id
from shared import config as C
from shared.models import Player
from shared.protocol import RECONNECT_EXPIRED, RECONNECT_PENDING


class Players:
    def __init__(self):
        self.members = {}
        self.addresses = {}
        self.tokens = {}
        self.ids = count(1)

    def add(self, name, address, now, capacity):
        if address in self.addresses:
            player = self.addresses[address]
            if player.name == name:
                return player
            raise ValueError("This UDP endpoint already has a player.")
        if len(self.members) >= capacity:
            raise ValueError("Room is full.")
        if any(p.name.casefold() == name.casefold() for p in self.members.values()):
            raise ValueError("That player name is already in use.")
        used = {p.color for p in self.members.values()}
        color = next(slot for slot in range(capacity) if slot not in used)
        player = Player(next(self.ids), name, color, event_id(), address, now)
        self.members[player.id] = self.tokens[player.token] = self.addresses[address] = player
        return player

    def resume(self, token, address, now):
        player = self.tokens.get(token)
        if (player is None or player.voluntary or
                not player.connected and now - player.disconnected >= C.RECONNECT_WINDOW):
            raise ValueError(RECONNECT_EXPIRED)
        if (address != player.address and player.connected
                and now - player.last_seen < C.CONNECTION_TIMEOUT):
            raise ValueError(RECONNECT_PENDING)
        occupied = self.addresses.get(address)
        if occupied is not None and occupied is not player:
            raise ValueError("The UDP endpoint already has a player.")
        self.addresses.pop(player.address, None)
        player.address = address
        player.last_seen = now
        player.disconnected = None
        player.keys = 0
        player.dash_requested = False
        self.addresses[address] = player
        return player

    def remove(self, player):
        self.members.pop(player.id, None)
        self.tokens.pop(player.token, None)
        if self.addresses.get(player.address) is player:
            self.addresses.pop(player.address)
