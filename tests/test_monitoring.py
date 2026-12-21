"""Docker gerektirmeyen arşiv, ileti ve dashboard sözleşmeleri."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from monitoring.boards import live,compare,system
from monitoring.model import direction,feedback,transform
from monitoring.history import archive
from monitoring.sink import parse
from streaming.schemas import encode


def example():
    return dict(schema_version=1,run_id="test",scenario="S1",seed=1,control_method="threshold",
        junction_id="K1",current_plan="fixed",requested_plan="main",traffic_level="HIGH",
        decision_type="CHANGE_PLAN",reason="high_main",source_window_start_s=80,source_window_end_s=90,
        source_metric_id="test:K1:80:90",decision_id="test:K1:80:90:threshold",
        last_produced_at_utc="2026-01-01T00:00:00+00:00",processed_at_utc="2026-01-01T00:00:01+00:00",
        decision_at_utc="2026-01-01T00:00:02+00:00",received_at_utc="2026-01-01T00:00:01.95+00:00",
        accepted_at_utc="2026-01-01T00:00:01.96+00:00",status="kept",verified=False)


class MonitorTests(unittest.TestCase):
    def test_clock_skew(self):
        d=example()
        row,=feedback(d)
        self.assertEqual(row["delivery_ms"],-50)
        self.assertEqual(row["total_ms"],1960)
        row,=feedback(dict(d,monotonic_ms=1955))
        self.assertEqual((row["quality"],row["total_ms"]),("monotonic",1955))

    def test_real_application_required(self):
        d=dict(example(),status="applied",phase=0,actual_plan="main",applied_s=91,
               verified_at_utc="2026-01-01T00:00:02.20+00:00")
        with self.assertRaises(ValueError):
            list(feedback(d))
        receipt,action=feedback(dict(d,verified=True))
        self.assertEqual((receipt["id"],action["sim_s"]),(action["id"],91))

    def test_duplicate_and_run(self):
        d=example()
        a,=parse("control",encode(d),"control:0:1",0)
        b,=parse("control",encode(d),"control:1:7",0)
        self.assertEqual(a,b)
        self.assertEqual(parse("control",encode(dict(d,run_id="wrong")),"a",0)[0]["kind"],"invalid")

    def test_bad_messages(self):
        for kind in ("raw","events","control","metrics","dlq"):
            for data in (b'broken',b'{}',b'null'):
                self.assertEqual(parse(kind,data,"bad",0)[0]["kind"],"invalid")

    def test_directions(self):
        self.assertEqual(direction("K1",2),"Sarı geçiş")
        self.assertEqual(direction("K2",6),"Damm")
        self.assertEqual(direction("K3",7),"Studio")

    def test_folder_escape(self):
        with TemporaryDirectory() as temp, self.assertRaises(ValueError):
            archive(Path(temp),{},dict(folder="..",status="ok"),dict(status="ok"))

    def test_provisioning(self):
        for build in (live,compare,system):
            board=build()
            self.assertEqual(len(set(p["id"] for p in board["panels"])),len(board["panels"]))
            occupied=set()
            for panel in board["panels"]:
                pos=panel["gridPos"]
                for x in range(pos["x"],pos["x"]+pos["w"]):
                    for y in range(pos["y"],pos["y"]+pos["h"]):
                        self.assertLess(x,24)
                        self.assertNotIn((x,y),occupied)
                        occupied.add((x,y))
            path=Path(__file__).resolve().parents[1]/"monitoring/dashboards"/(build.__name__+".json")
            self.assertEqual(json.loads(path.read_text(encoding="utf8")),board)

    def test_one_snapshot_per_run(self):
        for build in (live, system):
            first, *rest = build()["panels"]
            sql = first["targets"][0]["rawSql"]
            self.assertEqual(sql.count("run_start"), 1)
            self.assertIn("ORDER BY at_ms DESC,run_id DESC", sql)
            self.assertIn("GROUP BY GROUPING SETS", sql)
            for p in rest:
                if p.get("transformations"):
                    self.assertEqual(p["datasource"]["uid"], "-- Dashboard --")
                    self.assertEqual(p["targets"], [dict(panelId=first["id"], refId="A", withTransforms=False)])
                for q in p.get("targets", []):
                    self.assertNotIn("${run:", q.get("rawSql", ""))

    def test_traffic_lines(self):
        charts = [p for p in live()["panels"] if p["type"] == "xychart"]
        self.assertEqual(len(charts), 2)
        for p, prefix in zip(charts, ("Q", "W")):
            self.assertIn("pluginVersion", p)
            self.assertEqual(p["fieldConfig"]["defaults"]["custom"]["show"], "lines")
            fields = p["transformations"][-1]["options"]["indexByName"]
            self.assertEqual(fields, {"Sn": 0, **{prefix+"K"+str(i): i for i in range(1,4)}})

    def test_paired_percentages(self):
        for p, field in zip(compare()["panels"][:3], ("wait_pct", "queue_pct", "co2_pct")):
            sql = p["targets"][0]["rawSql"]
            self.assertIn("FROM traffic.comparison", sql)
            self.assertIn("avgOrNull("+field+")", sql)
            self.assertIn("Eşleşme yok", sql)
            colors = [m["options"]["result"]["color"] for m in p["fieldConfig"]["defaults"]["mappings"]]
            self.assertNotEqual(colors[0], colors[1])
