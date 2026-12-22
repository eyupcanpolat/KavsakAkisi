"""Gerçek bağlantı dökümü, çevrim, ödül ve doğrulama sözleşmeleri."""
from contextlib import closing, redirect_stdout
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pilot import ROOT
from scenario import prepare_scenario
from rl.env import (AGENTS, APPROACHES, Corridor, components, cycle_features, direction_index,
                    reverse_scale, reward)

CFG = json.loads((ROOT/"config/madqn100.json").read_text())
W = CFG["reward"]


class ContractTests(unittest.TestCase):
    def test_controlled_edges(self):
        inventory = json.loads((ROOT/"control/network.json").read_text())
        for j in AGENTS:
            links = inventory[j]["links"]
            phases = inventory[j]["phases"]
            for edge,(index,phase) in APPROACHES[j].items():
                indices = [i for i,group in enumerate(links) if group and
                           group[0][0].rsplit("_",1)[0] == edge]
                self.assertTrue(indices)
                self.assertEqual(direction_index(j,edge,False),index)
                for i in indices:
                    green = [p for p,(_,states) in enumerate(phases) if states[i] in "gG"]
                    if phase is None:
                        self.assertEqual(green,[0,1,3,4,6,7])
                        self.assertIsNone(direction_index(j,edge,True))
                    else:
                        self.assertEqual(green,[phase,phase+1])
                        self.assertEqual(direction_index(j,edge,True),index)
        with self.assertRaises(KeyError):
            direction_index("K1","unmapped",True)

    def test_reverse_and_window(self):
        for v in range(100):
            self.assertLess(reverse_scale(v),reverse_scale(v+1))
        w = dict(q=[10,0,0],peak=[1,0,0],initial=[1,0,0],arrivals=[1,25,0])
        self.assertEqual(cycle_features(w,"main",90)[4],1.)
        self.assertLess(cycle_features(w,"main",90,True)[4],1.)
        self.assertAlmostEqual(cycle_features(w,"main",90,duration=10)[0],.1)
        with self.assertRaises(ValueError):
            Corridor(dict(W,window=91))

    def test_component_accounting(self):
        stats = dict(main_fraction=.8,main_delay=3,side_delay=20,side_tail=.5,exits=12,
                     changed=1,queue=5)
        parts = components(stats,W)
        self.assertAlmostEqual(parts["tail_cost"],-.125)
        self.assertAlmostEqual(parts["side_cost"],-.8*20/60)
        self.assertAlmostEqual(sum(parts.values()),reward(stats,W))
        self.assertAlmostEqual(reward(dict(stats,changed=0),W)-reward(stats,W),.025)
        v = components(stats,dict(W,volume_share=1.))
        self.assertAlmostEqual(v["main_cost"],-.8*.8*3/30)
        self.assertAlmostEqual(v["side_cost"],-.8*.2*20/30)

    def test_same_history_and_common_interface(self):
        base = dict(json.loads((ROOT/"config/pilot.json").read_text()),seed=411)
        initial = []
        with TemporaryDirectory() as tmp, (Path(tmp)/"test.log").open("w") as log, redirect_stdout(log):
            # S2'nin artışı ve S3'ün kapanması 270'te. İlk 180 sn bilgi taşımamalı.
            for name,fast in (("S1",False),("S2",True),("S3",True)):
                config, folder = prepare_scenario(base,ROOT/f"config/scenarios/{name}.json",Path(tmp))
                with closing(Corridor(W,fast=fast)) as env:
                    obs, info = env.reset(config,folder)
                    self.assertEqual(tuple(obs),info["agents"])
                    self.assertEqual(info["agents"],AGENTS)
                    self.assertEqual(info["state"],sum((obs[j] for j in AGENTS),()))
                    self.assertTrue(all(all(m) for m in info["masks"].values()))
                    self.assertNotIn("670062909#1_1",env.groups["K3"][1])
                    self.assertIn("81639675#1_1",env.groups["K3"][1])
                    after,scores,end,cut,meta = env.step(dict(K3=1,K2=2,K1=0))
                    self.assertEqual((end,cut),(False,False))
                    self.assertEqual(tuple(scores),AGENTS)
                    self.assertEqual(meta["state"],sum((after[j] for j in AGENTS),()))
                    self.assertAlmostEqual(meta["team"],sum(scores.values())/3)
                    initial.append((obs,after,scores))
                    if name=="S3":
                        while not cut:
                            after,_,end,cut,meta = env.step(dict.fromkeys(AGENTS,0))
                        self.assertFalse(end)
                        self.assertEqual(meta["second"],1170)
                        self.assertFalse(any(any(m) for m in meta["masks"].values()))
                        self.assertEqual(len(env.records),36)
            self.assertEqual(initial[0],initial[1])
            self.assertEqual(initial[0],initial[2])

    @unittest.skipUnless(importlib.util.find_spec("torch"),"PyTorch yok")
    def test_rank_and_censoring(self):
        from rl.validation import rank, CASES, trip_metrics
        complete = [dict(name=n,seed=s,wait=20,side=40,p95=60,unfinished=0,teleports=0) for n,s in CASES]
        self.assertEqual(rank(complete),(0,0,31.))
        self.assertGreater(rank([dict(r,wait=1,unfinished=1) for r in complete]),rank(complete))
        with self.assertRaises(ValueError):
            rank(complete[:-1])
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"trips.xml"
            path.write_text("<tripinfos>"+"".join(
                f'<tripinfo id="{vehicle}" depart="1" arrival="{arrival}" waitingTime="{delay}">'
                '<emissions CO2_abs="10"/></tripinfo>'
                for vehicle,arrival,delay in [("giden.1",100,2),("newton.2",50,5),("damm.3",-1,80)]
            )+"</tripinfos>")
            r = trip_metrics(path,4,900)
            self.assertEqual((r["unfinished"],r["not_departed"],r["p95"],r["observed"]),(2,1,5,29))
