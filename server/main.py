import argparse
import logging

from server.session import GameServer
from shared import config as C


def main():
    parser = argparse.ArgumentParser(description="Last Zone authoritative UDP server")
    parser.add_argument("--host", default=C.HOST)
    parser.add_argument("--port", type=int, default=C.PORT)
    parser.add_argument("--max-players", type=int, default=C.MAX_PLAYERS)
    parser.add_argument("--duration", type=int, default=C.MATCH_DURATION, help="seconds, 5-3600")
    parser.add_argument("--speed", type=float, default=C.MOVE_SPEED)
    parser.add_argument("--zone-damage", type=float, default=C.ZONE_DAMAGE)
    parser.add_argument("--seed", type=int, help="optional deterministic map events for tests")
    parser.add_argument("--debug", action="store_true", help="log rejected datagrams")
    args = parser.parse_args()
    if not (0 <= args.port <= 65535 and C.MIN_PLAYERS <= args.max_players <= C.MAX_PLAYERS
            and 5 <= args.duration <= 3600 and 1 <= args.speed <= 1400
            and 0 <= args.zone_damage <= 1000):
        parser.error("Invalid port, player limit, duration, speed, or zone damage.")
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    rules = C.Rules(args.duration, args.speed, args.zone_damage, args.max_players)
    try:
        GameServer(args.host, args.port, rules, args.seed).serve()
    except KeyboardInterrupt:
        logging.info("Server stopped.")
    except OSError as exc:
        logging.error("UDP server could not run: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
