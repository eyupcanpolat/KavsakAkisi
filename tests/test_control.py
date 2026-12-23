"""Docker olmadan politika, mesaj ve gerçek SUMO çevrimi."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

import traci
from control.signal_plans import CFG, install, switch
from control.threshold import Policy, level
from pilot import ROOT, SUMO_DIR, start_fixed
from streaming.schemas import CONFIG, utc

try:
    from control.controller import Controller, validate
except ModuleNotFoundError as exc:
    if exc.name != "confluent_kafka":
        raise
    Controller = None


def metric(start, busy="main_forward", run="A", plan="fixed", wait=0):
    def sample(name):
        return dict(sample_count=10, lane_count=2, length_m=160., max_queue=7,
                    mean_queue=6 if name==busy else 0, mean_occupancy=0,
                    mean_waiting_per_vehicle=wait if name=="newton" else 0)
    return dict(schema_version=1, run_id=run, scenario="S1", seed=101, junction_id="K1",
                control_method="threshold", current_plan=plan, total_steps=300, sample_count=10,
                metric_id=f"{run}:K1:{start}:{start+10}", window_start_s=start, window_end_s=start+10,
                first_produced_at_utc=utc(),last_produced_at_utc=utc(),processed_at_utc=utc(),
                approaches={k:sample(k) for k in CONFIG["approaches"]["K1"].values()})


class PolicyTests(unittest.TestCase):
    def test_levels(self):
        self.assertEqual([level(x) for x in (0,.35,.7)],["LOW","MEDIUM","HIGH"])

    def test_hysteresis(self):
        self.assertEqual(level(.51,"HIGH"),"HIGH")
        self.assertEqual(level(.49,"HIGH"),"MEDIUM")
        self.assertEqual(level(.25,"MEDIUM"),"MEDIUM")
        self.assertEqual(level(.21,"MEDIUM"),"LOW")

    def test_main_and_side(self):
        for approach,plan in (("main_forward","main"),("newton","side")):
            p = Policy()
            for t in range(0,70,10):
                p.decide(metric(t,None))
            self.assertEqual(p.decide(metric(70,approach))["decision_type"],"WAIT_HYSTERESIS")
            self.assertEqual(p.decide(metric(80,approach))["requested_plan"],plan)

    def test_starvation(self):
        p = Policy()
        for t in range(0,90,10):
            d = p.decide(metric(t,wait=60))
        self.assertEqual(d["decision_type"],"PREVENT_STARVATION")
        self.assertEqual(d["requested_plan"],"side")

    def test_gap_and_order(self):
        p = Policy()
        p.decide(metric(0))
        self.assertEqual(p.decide(metric(20))["consecutive"],1)
        self.assertIsNone(p.decide(metric(10)))
        self.assertIsNone(p.decide(metric(20)))
        self.assertEqual(p.decide(metric(30,run="B"))["consecutive"],1)

    def test_both_high_and_blocked(self):
        p = Policy()
        for t in range(0,90,10):
            m = metric(t)
            m["approaches"]["newton"]["mean_queue"] = 6
            d = p.decide(m)
        self.assertEqual(d["candidate"],"fixed")
        m = metric(90)
        m.update(junction_id="K3",metric_id="A:K3:90:100")
        a = m["approaches"]
        a["studio"] = a.pop("newton")
        a["main_reverse_exit"] = dict(a.pop("leibniz"),mean_occupancy=61)
        self.assertEqual(p.decide(m)["reason"],"exit_blocked")

    def test_identity_and_final_window(self):
        p = Policy()
        p.decide(metric(0))
        self.assertIsNone(p.decide(dict(metric(10),seed=202)))
        for t in range(10,300,10):
            d = p.decide(metric(t))
        self.assertEqual(d["decision_type"],"KEEP_CURRENT")

    def test_interval(self):
        p = Policy()
        p.decide(metric(0))
        self.assertEqual(p.decide(metric(10))["decision_type"],"WAIT_MIN_INTERVAL")
        p.decide(metric(90,"newton",plan="main"))
        self.assertEqual(p.decide(metric(100,"newton",plan="main"))["requested_plan"],"main")

    def test_incomplete_fixed_expire(self):
        p = Policy()
        self.assertIsNone(p.decide(dict(metric(0),control_method="fixed")))
        self.assertIsNone(p.decide(dict(metric(0),sample_count=9)))
        self.assertIsNone(p.decide(dict(metric(0),approaches={})))
        p.decide(metric(0))
        with patch("control.threshold.time.monotonic",return_value=1e12):
            p.expire()
        self.assertFalse(p.states)


@unittest.skipIf(Controller is None,"requirements-streaming.txt")
class ConsumerTests(unittest.TestCase):
    def test_contract(self):
        m = metric(0)
        d = Policy().decide(m)
        def check(row, seen=()):
            validate(row,m,{"K1":"fixed"},10,seen)
        check(d)
        with self.assertRaises(ValueError):
            check(d,{d["decision_id"]})
        for field,value in [("run_id","B"),("requested_plan","invalid"),("junction_id","K2"),
                            ("control_method","fixed"),("source_window_end_s",20),
                            ("expires_at_utc",(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()),
                            ("decision_at_utc","2026-12-23T12:00:00")]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                check(dict(d,**{field:value}))

    def test_live_window_uses_local_deadline_despite_clock_skew(self):
        m = metric(0)
        now = datetime.now(timezone.utc)
        for seconds in (-60, 60):
            with self.subTest(seconds=seconds):
                issue = now + timedelta(seconds=seconds)
                decision = dict(Policy().decide(m), decision_at_utc=issue.isoformat(),
                                expires_at_utc=(issue+timedelta(seconds=CFG["ttl_s"])).isoformat())
                foreign = dict(decision, run_id="B")
                stream = SimpleNamespace(base=m, sent_at={"K1":0}, feedback={})
                with patch("control.controller.Consumer"), patch("control.controller.utc", return_value=now.isoformat()):
                    c = Controller(stream, {"K1":"id"}, None)
                    c.client.poll.side_effect = [Mock(error=lambda: None, value=lambda d=d: json.dumps(d))
                                                 for d in (foreign, decision)]
                    c.boundary("A", 10)
                self.assertEqual([r["error"] for r in c.errors], ["foreign_run"])
                self.assertEqual([r["decision_id"] for r in c.rows], [decision["decision_id"]])

    def test_message_after_monotonic_deadline_is_not_accepted(self):
        c = Controller.__new__(Controller)
        c.signals, c.timeouts, c.client = {"K1":"id"},0,Mock()
        with patch.dict(CFG,timeout_s=1), patch("control.controller.time.monotonic",
                                             side_effect=[0, .75, 1.01, 1.02]):
            with self.assertRaisesRegex(TimeoutError, "K1"):
                c.boundary("A", 10)
        self.assertEqual(c.timeouts, 1)
        c.client.poll.assert_called_once_with(.25)

    def test_timeout_and_broker_error(self):
        c = Controller.__new__(Controller)
        c.signals, c.timeouts, c.client = {"K1":"id"},0,Mock()
        with patch.dict(CFG,timeout_s=0), self.assertRaises(TimeoutError):
            c.boundary("A",10)
        self.assertEqual(c.timeouts,1)
        c.client.poll.return_value.error.return_value = "offline"
        with self.assertRaisesRegex(RuntimeError,"offline"):
            c.boundary("A",10)

    def test_no_second_command(self):
        c = Controller.__new__(Controller)
        c.signals, c.base = {"K1":"id"},dict(total_steps=200)
        c.plans, c.last = {"K1":"fixed"},{"K1":0}
        c.active = {"K1":{"main":0,"fixed":0}}
        row = dict(requested_plan="main",source_window_end_s=90,decision_id="test")
        c.pending = {"K1":row}
        with patch("control.controller.traci.trafficlight") as t, patch("control.controller.switch") as command:
            t.getPhase.return_value = 0
            t.getSpentDuration.return_value = 1
            command.return_value = dict(actual_plan="main",verified=True)
            c.step(91)
            c.step(92)
            command.assert_called_once()
            self.assertEqual((row["decision_id"],row["status"],row["applied_s"]),("test","applied",91))


class RealSignals(unittest.TestCase):
    def test_cycles_and_readback(self):
        config = json.loads((ROOT/"config/pilot.json").read_text())
        signals = config["signals"]
        traci.start([str(SUMO_DIR/"bin/sumo"),"-n",str(SUMO_DIR/config["network"]),"--no-step-log"])
        t = traci.trafficlight
        try:
            for j,s in signals.items():
                start_fixed(s)
                install(j,s)
                with self.assertRaises(ValueError):
                    switch(s,"unknown")
            for second in range(1,272):
                traci.simulationStep()
                for j,s in signals.items():
                    if second==10:
                        before = t.getNextSwitch(s)
                        self.assertIsNone(switch(s,"fixed"))
                        self.assertEqual(before,t.getNextSwitch(s))
                        with self.assertRaises(RuntimeError):
                            switch(s,"side")
                    if second in (91,181,271):
                        target = {91:"main",181:"side",271:"fixed"}[second]
                        result = switch(s,target)
                        self.assertTrue(result["verified"])
                        self.assertEqual(result["actual_plan"],target)
                    spec = CFG["plans"][j]
                    baseline = next(p for p in t.getAllProgramLogics(s) if p.programID=="fixed")
                    durations = dict(zip(spec["phases"],spec[t.getProgram(s)]))
                    cycle = [i for i,p in enumerate(baseline.phases) for _ in range(int(durations.get(i,p.duration)))]
                    self.assertEqual(t.getPhase(s),cycle[(second-1)%90])
        finally:
            traci.close()
