import csv
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from experiments import batch, change, statistics, summarize, windows
from metrics import co2_metrics, stop_count, throughput


def read(path):
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


class MetricTests(unittest.TestCase):
    def test_stop_transitions(self):
        self.assertEqual(stop_count([0, 0, 0.05]), 0)
        self.assertEqual(stop_count([0, 1, 0, 0, 0, 0.1, 1, 0.05]), 2)
        self.assertEqual(stop_count([1, 0.1, 0.13, 0.07, 0.2, 0]), 2)

    def test_throughput_and_boundaries(self):
        times = [0, 269, 270, 630, 899, 900, 1199, 1200]
        periods = list(windows(dict(demand_seconds=900, clearance_seconds=300), {270, 630}))
        self.assertEqual([throughput(times, a, b)["arrivals"] for a, b in periods], [2, 1, 2, 2])
        self.assertEqual(throughput(times, 0, 900)["veh_h"], 20)
        self.assertEqual(throughput(times, 0, 1200)["veh_s"], 7/1200)
        with self.assertRaises(ValueError):
            throughput(times, 0, 0)

    def test_co2(self):
        self.assertEqual(co2_metrics(1000000, 2, 4000),
                         dict(co2_total_g=1000, co2_total_kg=1, co2_per_vehicle_g=500, co2_g_km=250))
        self.assertIsNone(co2_metrics(0, 0, 0)["co2_g_km"])

    def test_statistics(self):
        self.assertEqual(statistics([1, 2, 3]), dict(mean=2, sd=1, min=1, max=3, n=3))
        self.assertIsNone(statistics([1])["sd"])
        self.assertIsNone(change(0, 5))
        self.assertAlmostEqual(change(3, 4), 100/3)

    def test_pairing(self):
        runs = [dict(scenario=s, seed=k, status=state, test=v) for s, k, state, v in
                [("S1", 1, "ok", 3), ("S1", 2, "ok", 8), ("S3", 1, "ok", 4), ("S3", 2, "failed", 12)]]
        stats, pairs = summarize(runs, ["S1", "S3"], [1, 2], "fixed")
        self.assertEqual(stats[1]["n"], 1)
        self.assertEqual(pairs[0]["difference"], 1)
        self.assertEqual(pairs[0]["seeds"], "1")


class BatchTests(unittest.TestCase):
    @patch("experiments.run", side_effect=RuntimeError("test error"))
    def test_failure(self, mock_run):
        with tempfile.TemporaryDirectory() as tmp:
            target, ok = batch(["S1"], [101, 202], outputs=Path(tmp))
            self.assertFalse(ok)
            self.assertEqual(mock_run.call_count, 2)
            self.assertEqual(read(target / "summary.csv"), [])
            self.assertEqual(read(target / "runs.csv")[0]["status"], "failed")
            self.assertIn("test error", (target / "report.md").read_text(encoding="utf-8"))

    def test_single_seed_sumo(self):
        with tempfile.TemporaryDirectory() as tmp:
            target, ok = batch(["S3"], [303], outputs=Path(tmp))
            self.assertTrue(ok, (target / "runs.csv").read_text())
            runs = read(target / "runs.csv")
            self.assertEqual(len(runs), 1)
            run = runs[0]
            folder = target / run["folder"]
            self.assertEqual(json.loads((target / "manifest.json").read_text())["runs"][0]["status"], "ok")
            self.assertTrue(all(r["sd"] == "" for r in read(target / "summary.csv")))
            self.assertEqual(read(target / "comparison.csv"), [])
            self.assertEqual(len(read(target / "junctions_summary.csv")), 15)
            periods = read(target / "periods.csv")
            self.assertEqual(len(periods), 4)
            self.assertEqual(sum(int(r["arrivals"]) for r in periods), int(run["arrived"]))
            self.assertEqual(sum(int(r["stops"]) for r in read(folder / "stops.csv")), int(run["total_stops"]))
            trips = ET.parse(folder / "trips.xml").findall("tripinfo")
            self.assertEqual(len(trips), int(run["departed"]))
            mg = sum(float(t.find("emissions").get("CO2_abs")) for t in trips)
            self.assertAlmostEqual(mg / 1e6, float(run["co2_total_kg"]))
            # Adım çıktısı varış hareketini içermez. İlk ekleme örneğini de dışarıda bırak.
            rates = {}
            for step in ET.parse(folder / "emissions.xml").getroot():
                for v in step:
                    rates.setdefault(v.get("id"), []).append(float(v.get("CO2")))
            for car in trips:
                self.assertEqual(len(rates[car.get("id")]), int(float(car.get("duration"))))
            self.assertGreater(mg, sum(sum(samples[1:]) for samples in rates.values()))
            self.assertIn("S3", (target / "report.md").read_text(encoding="utf-8"))
