"""Docker gerektirmeyen akış sözleşmesi testleri."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from streaming.producer import Sender, TrafficStream, measurement
from streaming.schemas import encode
from streaming.state import connect, stage, expire
from streaming.windows import aggregate, bounds, indicators, validate


def example(step=1, run="A"):
    base = dict(schema_version=1, run_id=run, scenario="S1", seed=101,
                control_method="fixed", total_steps=2)
    lane = dict(lane_id="143308542#8_1", edge_id="143308542#8", approach_id="main_forward",
                length_m=131.86, vehicle_count=0, halted_count=0, waiting_time_s=0.,
                mean_speed_m_s=None, occupancy_pct=0.)
    return measurement(base, step, "K1", "signal", "fixed", 0, "rrGG",
                       ([], 0, None, 0., 0.), [lane], False)


class StreamingTests(unittest.TestCase):
    def test_empty(self):
        row = example()
        validate(row)
        self.assertEqual(row["event_id"], "A:K1:1")
        self.assertIn(b'"mean_speed_m_s":null', encode(row))
        self.assertIsNone(indicators([row])["mean_waiting_per_vehicle"])
        self.assertIsNone(indicators([row])["mean_speed"])

    def test_invalid(self):
        for key, value in [("vehicle_count", -1), ("halted_count", 2), ("mean_speed_m_s", -3),
                           ("occupancy_pct", 101), ("junction_id", "K4"), ("simulation_step", 0),
                           ("simulation_time_s", 12), ("lanes", []), ("waiting_time_s", float("nan"))]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(example() | {key: value})
        row = example()
        del row["signal_id"]
        with self.assertRaises(ValueError):
            validate(row)
        with self.assertRaises(ValueError):
            encode({"value": float("inf")})

    def test_windows(self):
        self.assertEqual(bounds(10, 23, 10), (0, 10))
        self.assertEqual(bounds(11, 23, 10), (10, 20))
        self.assertEqual(bounds(23, 23, 10), (20, 23))

    def test_weighted_speed(self):
        values = indicators([example(), example() | dict(vehicle_count=3, mean_speed_m_s=2),
                             example() | dict(vehicle_count=1, mean_speed_m_s=10, waiting_time_s=8)])
        self.assertEqual(values["mean_speed"], 4)
        self.assertEqual(values["mean_waiting_per_vehicle"], 2)
        self.assertEqual(values["mean_waiting"], 8/3)

    def test_boundary_hook(self):
        stream = TrafficStream.__new__(TrafficStream)
        stream.sender = Mock()
        stream.base = {"run_id": "A", "total_steps": 13}
        calls = []
        for second in range(1, 14):
            stream.window_boundary(second, lambda run, end: calls.append((run, end)))
        self.assertEqual(calls, [("A", 10), ("A", 13)])
        self.assertEqual(stream.sender.flush.call_count, 2)

    def test_out_of_order_restart_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.sqlite"
            db = connect(path)
            self.assertIsNone(stage(db, example(2), 42))
            self.assertIsNone(stage(db, example(1, "B"), 42))
            db.commit()
            db.close()
            db = connect(path)
            try:
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    stage(db, example(2), 42)
                a = aggregate(stage(db, example(1), 42))
                b = aggregate(stage(db, example(2, "B"), 42))
                self.assertEqual(a["sample_count"], 2)
                self.assertNotEqual(a["metric_id"], b["metric_id"])
                self.assertIn("main_forward", b["approaches"])
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    stage(db, example(1), 42)
                expire(db, 10000000)
                self.assertEqual(db.execute("select count(*) from samples").fetchone()[0], 0)
            finally:
                db.close()

    def test_unconfirmed_delivery(self):
        sender = Sender.__new__(Sender)
        sender.sent, sender.acked, sender.errors = 1, 0, []
        sender.client = Mock()
        sender.client.flush.return_value = 0
        sender.delivered("failure", None)
        with self.assertRaises(RuntimeError):
            sender.flush()
