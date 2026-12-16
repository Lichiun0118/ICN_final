import argparse
import sys

from shared import config as C


def main():
    parser = argparse.ArgumentParser(description="Last Zone graphical UDP client")
    parser.add_argument("--host", help="initial server address (default: last used)")
    parser.add_argument("--port", type=int, help="initial UDP port (default: last used)")
    parser.add_argument("--name", help="initial player name (default: last used)")
    parser.add_argument("--test-mode", action="store_true")
    parser.add_argument("--delay", type=int, choices=C.SIM_DELAYS, default=0)
    parser.add_argument("--loss", type=int, choices=C.SIM_LOSSES, default=0)
    parser.add_argument("--reorder", action="store_true")
    parser.add_argument("--csv", metavar="PATH", help="save periodic network samples")
    parser.add_argument("--self-test", action="store_true",
                        help="host a room, join it and chat, then exit with 0 if all worked")
    args = parser.parse_args()
    if args.port is not None and not 1 <= args.port <= 65535:
        parser.error("UDP port must be between 1 and 65535.")
    if (args.delay or args.loss or args.reorder) and not args.test_mode:
        parser.error("Simulation options require --test-mode.")
    try:
        from client.game import Game
    except ModuleNotFoundError as exc:
        if exc.name == "pygame":
            parser.exit(1, "Pygame is missing. Install it with pip install -r requirements.txt.\n")
        raise
    if args.self_test:
        from client.selftest import run
        sys.exit(run())
    try:
        Game(args).run()
    except OSError as exc:
        parser.exit(1, f"Could not run Last Zone: {exc}\n")


if __name__ == "__main__":
    main()
