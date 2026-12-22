"""QMIX ve MAPPO için matematik, kayıt ve gerçek SUMO sözleşmeleri."""
import importlib.util
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from contextlib import redirect_stdout
import json

HAS_TORCH = importlib.util.find_spec("torch") is not None
if HAS_TORCH:
    import torch
    from rl.env import AGENTS,DIM
    from rl.team import config,create,save,load,episode
    from rl.networks import vector
    from rl.mappo import gae,distribution,surrogate
    from rl.qmix import Mixer
    from pilot import ROOT,run
    from scenario import prepare_scenario


def transition(model,i):
    # Sayısal birim testi girdileri. Eğitim ve performans ölçümü bu verileri kullanmaz.
    obs = tuple((i/100.,)*DIM for _ in AGENTS)
    masks = ((True,False,True),)*3
    actions,_,extra = model.act(obs,masks)
    cut = (i+1)%12==0
    return dict(obs=obs,state=sum(obs,()),actions=actions,masks=masks,after=obs,next_state=sum(obs,()),
                reward=float(i%5-2),end=False,cut=cut,next_masks=((False,)*3,)*3 if cut else masks,**extra)


@unittest.skipUnless(HAS_TORCH,"PyTorch isteğe bağlı")
class NetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_mixer_global_and_monotone(self):
        torch.manual_seed(40)
        m = Mixer(16)
        state = torch.randn(32,45)
        u = torch.randn(32,3,requires_grad=True)
        self.assertTrue(all((w>=0).all() for w in m.weights(state)))
        self.assertTrue((torch.autograd.grad(m(u,state).sum(),u)[0]>=0).all())
        self.assertFalse(torch.allclose(m(u,state),m(u,state+1)))
        self.assertFalse(torch.allclose(m(u,state),u.sum(-1)))

    def test_mask_and_double_q(self):
        model = create(config("qmix"))
        with torch.no_grad():
            for net in (model.local,model.target_local):
                for p in net.parameters():
                    p.zero_()
            for net in model.local.heads:
                net[-1].bias.copy_(torch.tensor([1.,99.,2.]))
            for net in model.target_local.heads:
                net[-1].bias.copy_(torch.tensor([8.,99.,3.]))
        obs = torch.zeros(2,3,15)
        state = torch.zeros(2,45)
        b = dict(after=obs,next_state=state,next_masks=torch.tensor([[[True,False,True]]*3]*2),
                 end=torch.tensor([False,True]),cut=torch.tensor([False,False]),reward=torch.ones(2))
        target = model.targets(b)
        expected = 1+model.c["gamma"]*model.target_mixer(torch.full((2,3),3.),state)
        self.assertAlmostEqual(target[0].item(),expected[0].item())
        self.assertEqual(target[1].item(),1.)
        self.assertEqual(model.local.decide("K1",[0.]*15,[True,False,True])[0],2)

    def test_joint_replay_sync_gradient(self):
        model = create(dict(config("qmix"),batch=2,sync=2))
        for i in range(2):
            row = transition(model,i)
            logs = model.add(row)
        self.assertEqual(model.replay[-1]["state"],sum(row["obs"],()))
        self.assertEqual(len(model.replay[-1]["actions"]),3)
        self.assertGreater(logs[0]["mixer_grad"],0.)
        self.assertFalse(torch.equal(vector(model.central),vector(model.target_mixer)))
        self.assertFalse(torch.equal(vector(model.local),vector(model.target_local)))
        model.add(transition(model,2))
        self.assertTrue(torch.equal(vector(model.central),vector(model.target_mixer)))
        self.assertTrue(torch.equal(vector(model.local),vector(model.target_local)))

    def test_policy_separation(self):
        for method in ("qmix","mappo"):
            model = create(config(method))
            x = torch.zeros(2,3,15)
            x[1,1:] = 1.
            logits = model.local(x)
            self.assertTrue(torch.allclose(logits[0,0],logits[1,0]))
            if method=="mappo":
                d = distribution(logits,torch.tensor([[[True,False,True]]*3]*2))
                self.assertTrue((d.probs[:,:,1]==0).all())
                self.assertFalse(torch.allclose(model.central(x[0].flatten()),model.central(x[1].flatten())))
            self.assertEqual(model.local.decide("K2",x[0,1].tolist(),[False,True,False])[0],1)

    def test_training_boundaries(self):
        for name in ("qmix","mappo"):
            with self.assertRaises(FileNotFoundError):
                load(None,name)
            with self.assertRaises(ValueError):
                create(dict(config(name),train=[511],validation=[512]))
            with self.assertRaises(ValueError):
                create(dict(config(name),seed=512))
            with self.assertRaises(ValueError):
                create(dict(config(name),gamma=1.2))

    def test_surrogate(self):
        logp = torch.tensor([1.5,.5]).log()
        loss,ratio = surrogate(logp,torch.zeros(2),torch.tensor([1.,-1.]),.2)
        self.assertTrue(torch.allclose(ratio,torch.tensor([1.5,.5])))
        self.assertAlmostEqual(loss.item(),-.2,places=6)

    def test_gae(self):
        # İlk iki adım birlikte. Gerçek terminalde bootstrap sıfır.
        # Süre kesintisinde sonraki geçerli durum kullanılır, devam eden bölüm taşınmaz.
        a,r = gae(torch.tensor([1.,2.,3.,9.]),torch.ones(4),torch.tensor([1.,100.,4.,1.]),
                  torch.tensor([False,True,False,True]),torch.tensor([False,False,True,False]),.5,.8)
        self.assertTrue(torch.allclose(a,torch.tensor([.9,1.,4.,8.])))
        self.assertTrue(torch.allclose(r,a+1))

    def test_rollout_gradients(self):
        model = create(dict(config("mappo"),rollout_episodes=2,batch=12))
        for i in range(23):
            self.assertEqual(model.add(transition(model,i)),[])
        self.assertEqual(model.updates,0)
        self.assertEqual(len(model.rollout[0]["old"]),3)
        logs = model.add(transition(model,23))
        self.assertEqual(len(logs),8)
        self.assertEqual(model.rollout,[])
        self.assertGreater(logs[0]["actor_grad"],0.)
        self.assertGreater(logs[0]["critic_grad"],0.)
        self.assertAlmostEqual(logs[0]["approx_kl"],0.,places=5)
        for m,v in zip([*model.local.heads,model.central],model.initial):
            self.assertFalse(torch.equal(vector(m),v))

    def test_checkpoint_continuation(self):
        for name in ("qmix","mappo"):
            model = create(dict(config(name),batch=12,rollout_episodes=2))
            for i in range(36):
                model.add(transition(model,i))
            with TemporaryDirectory() as tmp:
                path = Path(tmp)/"model.pt"
                save(path,model,[dict(episode=3)])
                _,policy = load(path,name)
                self.assertTrue(torch.equal(vector(policy),vector(model.local)))
                with self.assertRaises(ValueError):
                    load(path,"qmix" if name=="mappo" else "mappo")
                def advance(agent):
                    for i in range(36,48):
                        agent.add(transition(agent,i))
                    return vector(agent)
                expected = advance(model)
                _,restored = load(path,name,resume=True)
                self.assertTrue(torch.equal(expected,advance(restored)))


@unittest.skipUnless(HAS_TORCH,"PyTorch isteğe bağlı")
class SumoTests(unittest.TestCase):
    def test_seeded_team_runs(self):
        torch.set_num_threads(1)
        base = dict(json.loads((ROOT/"config/pilot.json").read_text()),seed=511)
        with TemporaryDirectory() as tmp, (Path(tmp)/"test.log").open("w") as log, redirect_stdout(log):
            for name in ("qmix","mappo"):
                model = create(config(name))
                path = Path(tmp)/(name+".pt")
                save(path,model,[dict(episode=0)])
                seen = {}
                for scenario in ("S1","S2","S3","S2"):
                    c,f = prepare_scenario(base,ROOT/f"config/scenarios/{scenario}.json",Path(tmp))
                    run(c,f,control=name,model=path,scenario=scenario)
                    trace = (f/(name+".csv")).read_bytes()
                    self.assertEqual(len(trace.splitlines()),37)
                    result = (trace,(f/"summary.json").read_bytes())
                    if scenario in seen:
                        self.assertEqual(seen[scenario],result)
                    seen[scenario] = result
