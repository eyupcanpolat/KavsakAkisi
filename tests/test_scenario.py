"""S1 talebi, gerçek TraCI ölçümleri ve sabit kontrol."""
import csv
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import traci

from pilot import ROOT, SUMO_DIR, measure, run
from scenario import prepare_scenario, replay


class ScenarioTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name)
        self.base = json.loads((ROOT / "config/pilot.json").read_text(encoding="utf-8"))
        self.scenario = ROOT / "config/scenarios/S1.json"

    def test_pilot_arrivals(self):
        _, arrived = run(self.base, self.output)
        self.assertEqual(arrived, 68)

    def test_seed_and_replay(self):
        settings, first = prepare_scenario(self.base, self.scenario, self.output)
        _, same = prepare_scenario(self.base, self.scenario, self.output)
        _, other = prepare_scenario(dict(self.base, seed=202), self.scenario, self.output)
        saved, copy = replay(first)
        self.assertEqual(settings["seed"], 101)
        self.assertEqual(saved, settings)
        self.assertEqual(len({first, same, other, copy}), 4)
        data = (first / "routes.rou.xml").read_bytes()
        self.assertEqual(data, (same / "routes.rou.xml").read_bytes())
        self.assertEqual(data, (copy / "routes.rou.xml").read_bytes())
        self.assertNotEqual(data, (other / "routes.rou.xml").read_bytes())
        vehicles = ET.fromstring(data).findall("vehicle")
        self.assertEqual(Counter(v.get("route") for v in vehicles),
                         dict(giden=70, donen=70, newton=20, damm=20, studio=20))
        times = [int(v.get("depart")) for v in vehicles]
        self.assertEqual(times, sorted(times))
        self.assertTrue(0 <= min(times) <= max(times) < settings["demand"]["demand_seconds"])

    def test_s1(self):
        settings, folder = prepare_scenario(self.base, self.scenario, self.output)
        checked = False

        def verify_sample(lanes):
            nonlocal checked
            result = measure(lanes)
            cars, halted, speed, waiting, occupancy = result
            if not checked and halted and waiting and speed > 0.1:
                vehicle = traci.vehicle
                ids = [v for v in vehicle.getIDList() if vehicle.getLaneID(v) in lanes]
                self.assertCountEqual(cars, ids)
                speeds = [vehicle.getSpeed(v) for v in ids]
                self.assertEqual(halted, sum(s < 0.1 for s in speeds))
                self.assertAlmostEqual(speed, sum(speeds) / len(ids))
                self.assertAlmostEqual(waiting, sum(vehicle.getWaitingTime(v) for v in ids))
                length = sum(vehicle.getLength(v) for v in ids)
                self.assertAlmostEqual(occupancy, 100 * length / sum(lanes.values()))
                checked = True
            return result

        with patch("pilot.measure", verify_sample):
            _, arrived = run(settings, folder)
        self.assertTrue(checked)
        trips = ET.parse(folder / "trips.xml").findall("tripinfo")
        self.assertEqual(arrived, settings["planned"])
        self.assertEqual(arrived, len(trips))
        self.assertTrue(all(float(t.get("arrival")) >= 0 for t in trips))
        with (folder / "junctions.csv").open(encoding="utf-8") as file:
            rows = list(csv.DictReader(file))
        net = ET.parse(SUMO_DIR / settings["network"])
        routes = ET.parse(folder / "routes.rou.xml")
        for name, signal in settings["signals"].items():
            sample = [r for r in rows if r["junction"] == name]
            self.assertEqual(len(sample), settings["seconds"])
            self.assertEqual({r["signal_id"] for r in sample}, {signal})
            self.assertEqual({r["plan"] for r in sample}, {"fixed"})
            phases = net.findall(f"tlLogic[@id='{signal}']/phase")
            cycle = [i for i, p in enumerate(phases) for _ in range(int(p.get("duration")))]
            self.assertEqual([int(r["phase"]) for r in sample],
                             [cycle[i % len(cycle)] for i in range(len(sample))])
            connections = {(c.get("from"), c.get("to"))
                           for c in net.findall(f"connection[@tl='{signal}']")}
            for direction in ("giden", "donen"):
                edges = routes.find(f"route[@id='{direction}']").get("edges").split()
                self.assertTrue(connections.intersection(zip(edges, edges[1:])))
            active = sample[:settings["demand"]["demand_seconds"]]
            queue = [int(r["halted"]) for r in active]
            self.assertGreater(sum(a > 0 and b == 0 for a, b in zip(queue, queue[1:])), 1)
            self.assertGreater(sum(int(r["vehicles"]) > 0 for r in active), len(active) / 2)
            self.assertEqual(int(sample[-1]["vehicles"]), 0)
            for row in sample:
                self.assertEqual(bool(row["mean_speed_m_s"]), int(row["vehicles"]) > 0)
                self.assertTrue(0 <= float(row["occupancy_pct"]) <= 100)
