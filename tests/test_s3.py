"""Geçici kapanmayı gerçek SUMO izinleri ve şerit kayıtlarıyla sınar."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from pilot import ROOT, run
from scenario import prepare_scenario, replay, validate_demand


def read_csv(path):
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


class ClosureTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name)
        self.base = json.loads((ROOT / "config/pilot.json").read_text(encoding="utf-8"))

    def prepare(self, scenario, seed=101):
        path = ROOT / "config/scenarios" / f"{scenario}.json"
        return prepare_scenario(dict(self.base, seed=seed), path, self.output)

    def test_equal_demand(self):
        for seed in (101, 202, 303):
            base, first = self.prepare("S1", seed)
            settings, second = self.prepare("S3", seed)
            event = settings["demand"].pop("incident")
            self.assertEqual(settings, base)
            self.assertEqual(event["type"], "lane_closure")
            self.assertEqual((event["start"], event["end"]), (270, 630))
            self.assertEqual((first / base["routes"]).read_bytes(),
                             (second / settings["routes"]).read_bytes())

    def test_invalid_incident(self):
        config, _ = self.prepare("S3")
        demand = config["demand"]
        for change in (dict(start=-1), dict(start=630), dict(end=269), dict(end=901),
                       dict(end=630.5), dict(start=True), dict(type="unknown"), dict(lane="")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_demand(dict(demand, incident=demand["incident"] | change),
                                demand["vehicles_per_hour"])

    def test_unknown_lane(self):
        config, folder = self.prepare("S3")
        config["demand"]["incident"]["lane"] = "missing_lane"
        with self.assertRaisesRegex(ValueError, "missing_lane"):
            run(config, folder)

    def test_closure_replay_and_recovery(self):
        config, folder = self.prepare("S3")
        event = config["demand"]["incident"]
        start, end = event["start"], event["end"]
        run(config, folder)
        events = read_csv(folder / "events.csv")
        self.assertEqual([(int(e["time_s"]), e["action"]) for e in events],
                         [(start, "start"), (end, "end")])
        before, after = events
        for row in events:
            self.assertEqual(row["lane"], event["lane"])
            self.assertEqual(row["success"], "True")
            self.assertEqual(row["verified"], "True")
            self.assertEqual(row["requested_disallowed"], row["actual_disallowed"])
        self.assertNotIn("passenger", before["before_disallowed"].split())
        self.assertIn("passenger", before["actual_disallowed"].split())
        self.assertEqual(before["actual_disallowed"], after["before_disallowed"])
        self.assertEqual(before["before_disallowed"], after["actual_disallowed"])

        def entries(path, lane, begin, finish):
            sample = [r for r in read_csv(path / "lanes.csv")
                      if r["lane"] == lane and begin < int(r["time_s"]) <= finish]
            self.assertEqual(len(sample), finish - begin)
            return sum(int(r["entries"]) for r in sample)

        self.assertEqual(entries(folder, event["lane"], start, end), 0)
        self.assertGreater(entries(folder, event["lane"], end, config["seconds"]), 0)
        self.assertGreater(entries(folder, "143308552#1_2", start, end), 0)
        summary = json.loads((folder / "summary.json").read_text())
        self.assertEqual(summary["teleports"], 0)
        self.assertEqual(summary["unfinished"], 0)

        saved, copy = replay(folder)
        run(saved, copy)
        for filename in ("routes.rou.xml", "junctions.csv", "lanes.csv", "events.csv", "summary.json"):
            self.assertEqual((folder / filename).read_bytes(), (copy / filename).read_bytes())

        base, normal = self.prepare("S1")
        run(base, normal)
        self.assertFalse((normal / "events.csv").exists())
        self.assertGreater(entries(normal, event["lane"], start, end), 0)
        for name in ("junctions.csv", "lanes.csv"):
            def initial(path):
                return [r for r in read_csv(path / name) if int(r["time_s"]) <= start]
            self.assertEqual(initial(normal), initial(folder))
