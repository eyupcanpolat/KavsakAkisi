from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET
import json

from pilot import ROOT, SUMO_DIR
from viewer3d.geometry import export_network, shape, world
from viewer3d.server import Viewer, tc


class ViewerTests(TestCase):
    def test_real_network_and_signal_link_indices(self):
        config = json.loads((ROOT / "config/pilot.json").read_text())
        path = SUMO_DIR / config["network"]
        scene = export_network(path, config["view_bounds"], config["signals"])
        self.assertEqual(world(100, 203, (100, 200)), (0, -3))
        xml = ET.parse(path).getroot()
        for name, signal in config["signals"].items():
            junction = scene["junctions"][name]
            self.assertEqual(junction["signal"], signal)
            expected = {(int(c.get("linkIndex")), f"{c.get('from')}_{c.get('fromLane')}")
                        for c in xml.findall("connection") if c.get("tl") == signal}
            self.assertEqual({(head["index"], head["lane"]) for head in junction["heads"]}, expected)
            state = xml.find(f"tlLogic[@id='{signal}']/phase").get("state")
            self.assertTrue(all(i < len(state) for i, _ in expected))
        incident = json.loads((ROOT / "config/scenarios/S3.json").read_text())["incident"]["lane"]
        raw = xml.find(f"edge/lane[@id='{incident}']")
        record = next(lane for lane in scene["lanes"] if lane["id"] == incident)
        self.assertEqual(record["points"], [world(*point, scene["origin"]) for point in shape(raw.get("shape"))])
        self.assertEqual(record["width"], float(raw.get("width", "3.2")))

    def test_snapshots_follow_new_and_departed_cars(self):
        viewer = Viewer({"origin": (100, 200)}, "S3", "fixed", 2)
        readings = {}
        car = {tc.VAR_POSITION:(103, 205), tc.VAR_ANGLE:90, tc.VAR_SPEED:10}
        def subscribe(key, fields):
            self.assertIn(tc.VAR_POSITION, fields)
            readings[key] = car
        vehicle = SimpleNamespace(getIDList=lambda: ["car"], getAllSubscriptionResults=lambda: readings,
                                  subscribe=subscribe, getLength=lambda _:4.5, getWidth=lambda _:1.8)
        with patch("viewer3d.server.traci.vehicle", vehicle):
            viewer.capture(1, {"K1":{"state":"Gr"}}, "real-lane")
            self.assertEqual(viewer.frame["cars"], [["car",3,-5,90,10,4.5,1.8]])
            self.assertEqual(viewer.frame["closed_lane"], "real-lane")
            self.assertEqual(viewer.frame["speed_kmh"], 36)
            vehicle.getIDList = lambda: []
            viewer.capture(2, {}, None)
            self.assertEqual(viewer.frame["cars"], [])
            self.assertEqual(viewer.frame["active"], 0)
            self.assertIsNone(viewer.frame["speed_kmh"])
