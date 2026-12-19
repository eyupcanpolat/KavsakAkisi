"""Ölçümü ve sabit planı sahte veri yerine SUMO üzerinde doğrular."""
import csv
import itertools
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from pilot import ROOT, SUMO_DIR, run


class CorridorTest(unittest.TestCase):
    def test_corridor(self):
        settings = json.loads((ROOT / "config/pilot.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            visits, arrived = run(settings, output)
            with (output / "junctions.csv").open(encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            trips = ET.parse(output / "trips.xml").getroot()

        self.assertEqual(list(visits), ["K1", "K2", "K3"])
        self.assertTrue(visits["K1"] < visits["K2"] < visits["K3"])
        self.assertGreater(float(trips.find("tripinfo[@id='izci']").get("arrival")), visits["K3"])
        finished = [trip for trip in trips if float(trip.get("arrival")) >= 0]
        self.assertEqual(arrived, len(finished))
        self.assertTrue(all(0 <= int(r["halted"]) <= int(r["vehicles"]) for r in rows))

        # Sabit program etiketi tek başına yeterli değil: iki tam çevrimi zamanla.
        net = ET.parse(SUMO_DIR / settings["network"])
        for key, signal in settings["signals"].items():
            sample = [r for r in rows if r["junction"] == key]
            self.assertEqual([int(r["time_s"]) for r in sample], list(range(1, settings["seconds"] + 1)))
            self.assertEqual({r["plan"] for r in sample}, {"fixed"})
            self.assertTrue(any(int(r["halted"]) > 0 for r in sample))
            phases = net.findall(f"tlLogic[@id='{signal}']/phase")
            expected = [(index, int(p.get("duration"))) for index, p in enumerate(phases)]
            actual = [(int(k), len(list(g))) for k, g in itertools.groupby(sample, lambda r: r["phase"])]
            self.assertEqual(actual[:2 * len(expected)], expected * 2)


if __name__ == "__main__":
    unittest.main()
