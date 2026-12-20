"""S2 ile S1 arasındaki tek talep farkını ve SUMO kayıtlarını denetler."""
import csv
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from pilot import ROOT, run
from scenario import prepare_scenario, replay, validate_demand


class DemandIncreaseTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name)
        self.base = json.loads((ROOT / "config/pilot.json").read_text(encoding="utf-8"))

    def prepare(self, name, seed=101):
        path = ROOT / "config/scenarios" / f"{name}.json"
        return prepare_scenario(dict(self.base, seed=seed), path, self.output)

    def test_paired_departures(self):
        for seed in (101, 202, 303):
            with self.subTest(seed=seed):
                base, first = self.prepare("S1", seed)
                settings, second = self.prepare("S2", seed)
                for key in ("signals", "network", "seconds", "seed"):
                    self.assertEqual(base[key], settings[key])
                self.assertEqual(settings["demand"], {
                    **base["demand"],
                    "increases": [{"start": 270, "end": 630, "vehicles_per_hour": {"giden": 840}}]
                })
                original = ET.parse(first / base["routes"]).findall("vehicle")
                vehicles = ET.parse(second / settings["routes"]).findall("vehicle")
                ids = {v.get("id") for v in original}
                self.assertEqual([v.attrib for v in original],
                                 [v.attrib for v in vehicles if v.get("id") in ids])
                extra = [v for v in vehicles if v.get("id") not in ids]
                self.assertEqual(len(extra), 56)
                self.assertTrue(all(v.get("route") == "giden" and 270 <= int(v.get("depart")) < 630
                                    for v in extra))
                self.assertEqual(len(vehicles), len({v.get("id") for v in vehicles}))
                self.assertEqual(len(vehicles), len({(v.get("route"), v.get("depart")) for v in vehicles}))
                times = [int(v.get("depart")) for v in vehicles]
                self.assertEqual(times, sorted(times))

    def test_seed(self):
        _, first = self.prepare("S2")
        _, same = self.prepare("S2")
        _, other = self.prepare("S2", 202)
        self.assertEqual((first / "routes.rou.xml").read_bytes(), (same / "routes.rou.xml").read_bytes())

        def extras(folder):
            return [v.get("depart") for v in ET.parse(folder / "routes.rou.xml").findall("vehicle")
                    if v.get("id").startswith("extra.")]

        self.assertNotEqual(extras(first), extras(other))

    def test_invalid_demand(self):
        base = dict(demand_seconds=90, clearance_seconds=10, vehicles_per_hour={"a": 100})
        period = dict(start=10, end=50, vehicles_per_hour={"a": 200})
        cases = [
            dict(demand_seconds=0), dict(clearance_seconds=-1), dict(vehicles_per_hour={"a": -1}),
            dict(increases=[period, dict(period, start=49, end=60)]),
            dict(increases=[dict(period, end=10)]), dict(increases=[dict(period, end=91)]),
            dict(increases=[dict(period, start=-1)]), dict(increases=[dict(period, start=1.5)]),
            dict(increases=[dict(period, vehicles_per_hour={"a": -1})]),
            dict(increases=[dict(period, vehicles_per_hour={"b": 200})]),
        ]
        for change in cases:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_demand(base | change, {"a"})
        validate_demand(dict(base, increases=[period, dict(period, start=50, end=90)]), {"a"})

    def test_sumo_replay(self):
        settings, first = self.prepare("S2")
        saved, second = replay(first)
        self.assertNotEqual(first, second)
        self.assertEqual(settings, saved)
        for config, folder in ((settings, first), (saved, second)):
            _, arrived = run(config, folder)
            info = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
            trips = ET.parse(folder / "trips.xml").findall("tripinfo")
            self.assertEqual(info["arrived"], arrived)
            self.assertEqual(info["departed"], sum(float(t.get("depart")) >= 0 for t in trips))
            self.assertEqual(info["unfinished"], info["not_departed"] + info["incomplete_after_departure"])
            self.assertEqual(info["planned"], arrived + info["unfinished"])
            self.assertEqual(info["teleports"], 0)
            with (folder / "junctions.csv").open(encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), config["seconds"] * len(config["signals"]))
            self.assertEqual({r["plan"] for r in rows}, {"fixed"})
        for name in ("routes.rou.xml", "junctions.csv", "summary.json"):
            self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())
