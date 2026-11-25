from shared import config as C


def host_id(players):
    return next((player.id for player in players if player.connected), None)


def start_error(players, requester):
    players = list(players)
    if requester != host_id(players):
        return "Only the host can start the match."
    if len(players) < C.MIN_PLAYERS:
        return "At least two players are required."
    if not all(p.connected and p.ready for p in players):
        return "All players must be connected and ready."
    return None
