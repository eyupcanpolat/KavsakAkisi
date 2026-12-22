"""Gerçek SUMO entegrasyonu ve isteğe bağlı MADQN sözleşmeleri."""
import contextlib
import importlib.util
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pilot import ROOT
from scenario import prepare_scenario
from rl.env import Corridor, AGENTS, DIM, reward
from control.signal_plans import PLANS

CFG = json.loads((ROOT/"config/madqn.json").read_text())
TORCH = importlib.util.find_spec("torch") is not None


def scenario(name, folder):
    base = json.loads((ROOT/"config/pilot.json").read_text())
    return prepare_scenario(dict(base,seed=511),ROOT/f"config/scenarios/{name}.json",folder)


class EnvironmentTests(unittest.TestCase):
    def test_real_cycles(self):
        with TemporaryDirectory() as temp, contextlib.closing(Corridor(CFG["reward"])) as env:
            with (Path(temp)/"test.log").open("w") as log, contextlib.redirect_stdout(log):
                for name in CFG["scenarios"]:
                    config, folder = scenario(name,Path(temp))
                    obs, info = env.reset(config,folder)
                    self.assertEqual(info["second"],90)
                    self.assertEqual(len(info["state"]),3*DIM)
                    with self.assertRaises(ValueError):
                        env.step(dict.fromkeys(AGENTS,3))
                    for i in range(12):
                        for j in AGENTS:
                            self.assertEqual(len(obs[j]),DIM)
                            self.assertTrue(all(math.isfinite(v) and abs(v)<=1 for v in obs[j]))
                        actions = {j:(i+k+1)%3 for k,j in enumerate(AGENTS)}
                        obs, r, term, trunc, info = env.step(actions)
                        self.assertAlmostEqual(info["team"],sum(r.values())/3)
                        self.assertEqual((term,trunc),(False,i==11))
                        for row in env.records[-3:]:
                            self.assertEqual(row["actual"],PLANS[actions[row["junction"]]])
                            self.assertEqual(row["phase"],0)
                            self.assertTrue(row["verified"])
                            self.assertEqual(row["applied_s"],row["selected_s"]+1 if row["changed"] else None)
                    self.assertEqual(len(env.records),36)
                    self.assertFalse(any(info["masks"]["K1"]))
                    with self.assertRaises(ValueError):
                        env.step(actions)
                    env.close()
                    self.assertEqual(len((folder/"junctions.csv").read_text().splitlines()),3601)
                    if name=="S3":
                        self.assertEqual(len((folder/"events.csv").read_text().splitlines()),3)

    def test_cycle_observation(self):
        from rl.env import cycle_features, delays
        empty = dict(initial=[0]*3, arrivals=[0]*3, q=[0]*3, peak=[0]*3)
        self.assertEqual(delays(empty),(0,0))
        # Karar anında boş olsa bile önceki 90 saniyenin kuyruğu korunur.
        side = dict(empty, arrivals=[0,0,2], q=[0,0,60], peak=[0,0,2])
        self.assertEqual(delays(side),(0,30))
        x = cycle_features(side,"side",90)
        self.assertEqual(len(x), DIM)
        self.assertEqual(x[10:13],(0.,0.,1.))
        self.assertGreater(x[2],0)
        self.assertAlmostEqual(x[9],1/3)

    def test_directional_penalty(self):
        w = json.loads((ROOT/"config/madqn50.json").read_text())["reward"]
        s = dict(queue=1,main_delay=20,side_delay=0,side_tail=0,changed=0,exits=1)
        self.assertEqual(reward(s,w),reward(dict(s,main_delay=0,side_delay=20),w))
        self.assertLess(reward(dict(s,side_tail=1),w),reward(s,w))

    def test_reward(self):
        stats = dict(queue=0,stopped_fraction=0,exits=0,starved=0,changed=0)
        self.assertEqual(reward(stats,CFG["reward"]),0)
        for key in stats:
            score = reward(dict(stats,**{key:1}),CFG["reward"])
            self.assertTrue(score>0 if key=="exits" else score<0)


@unittest.skipUnless(TORCH,"İsteğe bağlı PyTorch yok")
class LearningTests(unittest.TestCase):
    def test_schedule_and_demand(self):
        from rl.train import next_epsilon, demand_path, validate, DIAGNOSTICS
        from scenario import generate_routes
        c = json.loads((ROOT/"config/madqn50.json").read_text())
        validate(c)
        with TemporaryDirectory() as tmp:
            for name in DIAGNOSTICS:
                path = demand_path(name)
                self.assertEqual(path.parent.name,"diagnostics")
                count = generate_routes(ROOT/"examples/pilot.rou.xml",json.loads(path.read_text()),
                                        411,Path(tmp)/name)
                self.assertGreater(count,0)
        e = 1.
        for i in range(600):
            e = next_epsilon(c,e)
            if i==143:
                self.assertAlmostEqual(e,.772)
        self.assertAlmostEqual(e,c["floor"])

    def test_decision_audit_rejects_timing_and_plan_errors(self):
        from rl.analysis import audit
        rows = [dict(junction=j,phase=0,previous="fixed",selected="fixed",actual="fixed",
                     selected_s=t,checked_s=t+1,applied_s=None,end_s=t+90,verified=True,
                     mask=[True]*3,q=[2.,1.,0.]) for t in range(90,1081,90) for j in AGENTS]
        run = dict(method="pilot50",decisions=rows)
        audit(run)
        for patch in (dict(end_s=179),dict(actual="main"),dict(mask=[False,True,True]),
                      dict(q=[1.,2.,0.]),dict(checked_s=90)):
            with self.assertRaises(ValueError):
                audit(dict(run,decisions=[dict(rows[0],**patch),*rows[1:]]))

    def test_seed_split(self):
        from rl.train import validate
        validate(CFG)
        for seed in [101,202,303,511]:
            with self.assertRaises(ValueError):
                validate(dict(CFG,train=[seed]))

    def test_mask_terminal(self):
        from rl.dqn import Agent, torch
        a = Agent(CFG,11,"cpu")
        x = [0.]*DIM
        for eps in (0.,1.):
            self.assertEqual(a.choose(x,[False,True,False],eps),1)
        with self.assertRaises(ValueError):
            a.choose(x,[False]*3)
        with torch.no_grad():
            for net in (a.online,a.target):
                for p in net.parameters():
                    p.zero_()
            a.online[-1].bias.copy_(torch.tensor([100.,2.,1.]))
            a.target[-1].bias.copy_(torch.tensor([100.,4.,9.]))
        y = a.targets([1.,1.,1.],[x]*3,[[False,True,True]]*2+[[False]*3],[False,True,True])
        self.assertTrue(torch.allclose(y,torch.tensor([1.+4.*CFG["gamma"],1.,1.])))

    def test_replay_resume(self):
        from rl.dqn import agents, load, save, torch
        c = dict(CFG,batch=2,capacity=3,sync=2)
        team = agents(c,"cpu")
        for a in team.values():
            self.assertIsNone(a.update())
            for n in range(4):
                a.buffer.append(((0.,)*DIM,0,n+1,(1.,)*DIM,(True,)*3,False))
            self.assertEqual([r[2] for r in a.buffer],[2,3,4])
            a.update()
            self.assertFalse(torch.equal(a.vector(),a.initial))
            self.assertTrue(torch.equal(torch.nn.utils.parameters_to_vector(a.target.parameters()),a.initial))
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.pt"
            save(path,c,team,1,.5,[])
            data, restored = load(path)
            self.assertEqual(data["epsilon"],.5)
            for j,a in team.items():
                b = restored[j]
                self.assertEqual(a.update(),b.update())
                self.assertTrue(torch.equal(a.vector(),b.vector()))
                self.assertTrue(torch.equal(b.vector(),torch.nn.utils.parameters_to_vector(b.target.parameters())))

    def test_repeat_evaluation(self):
        from rl.dqn import agents, save
        from rl.evaluate import evaluate
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.pt"
            save(path,CFG,agents(CFG,"cpu"),0,1.,[])
            outputs = []
            with (Path(tmp)/"test.log").open("w") as log, contextlib.redirect_stdout(log):
                for _ in range(2):
                    c,f = scenario("S2",Path(tmp))
                    evaluate(c,f,path)
                    outputs.append([(f/file).read_bytes() for file in ("madqn.csv","summary.json")])
            self.assertEqual(*outputs)
