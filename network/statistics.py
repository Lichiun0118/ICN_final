import csv


class SnapshotStats:
    """Tracks distinct frames and corrects estimated gaps for recent reordering."""
    WINDOW = 256

    def __init__(self):
        self.first = self.high = None
        self.seen = set()
        self.unique = self.out_of_order = 0

    def observe(self, frame):
        if self.first is None:
            self.first = self.high = frame - 1
        newest = frame > self.high
        if not newest:
            self.out_of_order += 1
        if frame > max(self.first, self.high - self.WINDOW) and frame not in self.seen:
            self.seen.add(frame)
            self.unique += 1
        if newest:
            self.high = frame
            if len(self.seen) > self.WINDOW:
                self.seen = {key for key in self.seen if key > self.high - self.WINDOW}
        return newest

    @property
    def loss(self):
        expected = self.high - self.first if self.first is not None else 0
        return (expected - self.unique) * 100 / expected if expected else 0.0


class Statistics:
    def __init__(self):
        self.sent = self.received = self.bytes = self.max_state_bytes = 0
        self.snapshots = SnapshotStats()

    def row(self, latency, rates):
        samples = latency.samples
        return {
            "sent_packets": self.sent, "received_packets": self.received,
            "received_bytes": self.bytes, "rtt_ms": latency.current,
            "average_rtt_ms": latency.average, "min_rtt_ms": min(samples, default=None),
            "max_rtt_ms": max(samples, default=None),
            "estimated_loss_pct": self.snapshots.loss,
            "out_of_order_packets": self.snapshots.out_of_order,
            "server_tick_hz": rates[0] / 10, "snapshot_hz": rates[1] / 10,
            "max_state_bytes": self.max_state_bytes,
        }


def csv_writer(file, fields):
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()
    return writer
