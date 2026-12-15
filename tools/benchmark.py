"""Drive one real IPv4 UDP server and multiple real UDP clients on loopback."""
import argparse
from pathlib import Path
import socket
from time import perf_counter, sleep  # time.monotonic() only ticks every 15.6 ms on Windows

from client.game_client import GameClient
from network.simulator import Simulator
from network.statistics import csv_writer
from server.session import GameServer
from shared import config as C
from shared.models import DOWN, LEFT, RIGHT, UP
from shared.protocol import PLAYING, RESULTS


def require_loopback():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind((C.LOCAL_HOST, 0))
        probe.settimeout(0.5)
        probe.sendto(b"last-zone", probe.getsockname())
        try:
            data, _ = probe.recvfrom(64)
        except TimeoutError as exc:
            raise RuntimeError("This environment could not receive a UDP loopback datagram.") from exc
        if data != b"last-zone":
            raise RuntimeError("Unexpected response to the UDP loopback check.")


class Experiment:
    def __init__(self, server, clients):
        self.server, self.clients = server, clients

    def step(self, now):
        self.server.step(now)
        for client in self.clients:
            client.update(now)

    def wait(self, test, timeout, label):
        deadline = perf_counter() + timeout
        while (now := perf_counter()) < deadline:
            self.step(now)
            if test():
                return now
            sleep(0.004)
        raise RuntimeError(f"Timed out waiting for {label}.")

    def run(self, args, save):
        count = len(self.clients)
        for client in self.clients:
            client.connect()
        self.wait(lambda: all(len(c.lobby) == count and c.status == "connected" for c in self.clients),
                  C.CONNECT_TIMEOUT + 2, "all clients to join")
        if len({c.id for c in self.clients}) != count:
            raise RuntimeError("Server assigned duplicate player IDs.")
        now = perf_counter()
        for client in self.clients:
            client.ready(True, now)
        host = next(c for c in self.clients if c.id == c.host)
        now = self.wait(lambda: all(all(p[3] for p in c.lobby) for c in self.clients),
                        C.RELIABLE_TIMEOUT, "ready state")
        host.control("START_REQUEST", now, epoch=host.epoch)
        start = self.wait(lambda: all(c.phase == PLAYING and c.state for c in self.clients),
                          C.COUNTDOWN + C.RELIABLE_TIMEOUT, "match snapshots")
        end = start + args.seconds + (C.RELIABLE_TIMEOUT if args.finish else 0)
        next_row = start
        movement = (RIGHT, DOWN, LEFT, UP)
        recent = {}
        positions = {}
        moved = set()
        writer = None
        while (now := perf_counter()) < end:
            elapsed = now - start
            for index, client in enumerate(self.clients):
                heading = int(elapsed / 1.2) + index
                client.keys_changed(movement[heading % len(movement)])
            self.step(now)
            if any(c.status != "connected" for c in self.clients):
                raise RuntimeError("At least one client lost the server connection.")
            for client in self.clients:
                if not client.state:
                    continue
                frame = client.state["frame"]
                if recent.setdefault(frame, client.state) != client.state:
                    raise RuntimeError(f"Clients received inconsistent payloads for frame {frame}.")
                local = next(p for p in client.state["p"] if p[0] == client.id)
                if positions.setdefault(client.id, local[1:3]) != local[1:3]:
                    moved.add(client.id)
            if len(recent) > 32:
                floor = max(recent) - 20
                recent = {frame: state for frame, state in recent.items() if frame > floor}
            done = all(c.phase == RESULTS and c.result for c in self.clients)
            if now >= next_row or done:
                next_row = now + 1.0
                for client in self.clients:
                    row = {"seconds": round(elapsed, 3), "player": client.name,
                           "phase": client.phase, "player_count": args.players,
                           "delay_ms_each_way": args.delay,
                           "configured_loss_pct_each_way": args.loss,
                           "reorder": args.reorder, "simulator_drops": client.simulator.dropped,
                           "control_retries": client.reliable.retries,
                           **client.stats.row(client.latency, client.rates),
                           "prediction_error_px": client.prediction_error}
                    if writer is None:
                        writer = csv_writer(save, list(row))
                    writer.writerow(row)
                save.flush()
            if done:
                expected = host.result["winners"], host.result["ranks"]
                if any((c.result["winners"], c.result["ranks"]) != expected for c in self.clients):
                    raise RuntimeError("Clients received inconsistent results.")
                break
            sleep(0.004)
        if args.finish and not done:
            raise RuntimeError("At least one client did not receive MATCH_END.")
        if not moved:
            raise RuntimeError("No authoritative movement was observed.")
        if any(c.latency.current is None for c in self.clients):
            raise RuntimeError("At least one client did not measure RTT.")
        max_packet = max(c.stats.max_state_bytes for c in self.clients)
        print(f"{count} UDP clients; movement observed for {len(moved)}; max STATE {max_packet} B")
        errors = [c.prediction_error for c in self.clients if c.prediction_error is not None]
        if errors:
            print(f"Prediction correction per snapshot: mean {sum(errors) / len(errors):.2f} px, "
                  f"worst client {max(errors):.2f} px")
        print(f"CSV: {args.csv}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, choices=(2, 4, 8), default=4)
    parser.add_argument("--seconds", type=int, default=12)
    parser.add_argument("--delay", type=int, choices=C.SIM_DELAYS, default=0)
    parser.add_argument("--loss", type=int, choices=C.SIM_LOSSES, default=0)
    parser.add_argument("--reorder", action="store_true")
    parser.add_argument("--finish", action="store_true", help="verify the result at the match time limit")
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--csv", type=Path, required=True)
    args = parser.parse_args()
    if not 5 <= args.seconds <= 3500:
        parser.error("--seconds must be between 5 and 3500")
    clients = []
    server = None
    try:
        require_loopback()
        rules = C.Rules(duration=args.seconds if args.finish else args.seconds + 10, damage=0)
        server = GameServer(C.LOCAL_HOST, 0, rules, args.seed)
        for index in range(args.players):
            simulated = Simulator(True, args.delay, args.loss, args.reorder, args.seed + index)
            clients.append(GameClient(*server.address, f"Test{index + 1}", simulated))
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", encoding="utf-8", newline="") as save:
            Experiment(server, clients).run(args, save)
    except (OSError, RuntimeError) as exc:
        parser.exit(1, f"Benchmark failed: {exc}\n")
    finally:
        for client in clients:
            client.close()
        if server:
            server.close()


if __name__ == "__main__":
    main()
