"""Bağımsız Double DQN. Ağlar arasında parametre veya örnek paylaşılmaz."""
import random
from collections import deque
from copy import deepcopy
from pathlib import Path

try:
    import torch
    from torch import nn
except ImportError as exc:
    raise ImportError("MADQN için requirements-rl.txt bağımlılıklarını kurun") from exc

from rl.env import AGENTS, DIM, PLANS


def device_for(name):
    if name == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    if name == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA kullanılamıyor. --device cpu seçin.")
    return name


class Agent:
    def __init__(self, cfg, seed, device):
        self.cfg, self.device = cfg, device
        self.rng = random.Random(seed)
        torch.manual_seed(seed)
        self.online = nn.Sequential(nn.Linear(DIM,64), nn.ReLU(), nn.Linear(64,64),
                                    nn.ReLU(), nn.Linear(64,len(PLANS))).to(device)
        self.target = deepcopy(self.online).requires_grad_(False)
        self.optimizer = torch.optim.Adam(self.online.parameters(), lr=cfg["lr"])
        self.buffer = deque(maxlen=cfg["capacity"])
        self.updates = 0
        self.initial = self.vector()

    def vector(self):
        return nn.utils.parameters_to_vector(self.online.parameters()).detach().cpu()

    def tensor(self, x, dtype=torch.float32):
        return torch.tensor(x, dtype=dtype, device=self.device)

    @torch.no_grad()
    def choose(self, obs, mask, epsilon=0.):
        valid = [i for i, enabled in enumerate(mask) if enabled]
        if not valid:
            raise ValueError("Geçerli aksiyon yok")
        if epsilon and self.rng.random() < epsilon:
            return self.rng.choice(valid)
        scores = self.online(self.tensor(obs))
        return scores.masked_fill(~self.tensor(mask, torch.bool), -torch.inf).argmax().item()

    @torch.no_grad()
    def targets(self, rewards, states, masks, done):
        allowed = self.tensor(masks, torch.bool)
        terminal = self.tensor(done, torch.bool)
        x = self.tensor(states)
        q = self.online(x).masked_fill(~allowed, -torch.inf)
        best = q.argmax(1, keepdim=True)
        future = self.target(x).gather(1, best).flatten()
        future = future.masked_fill(terminal | ~allowed.any(1), 0.)
        return self.tensor(rewards) + self.cfg["gamma"] * future

    def update(self):
        c = self.cfg
        if len(self.buffer) < c["batch"]:
            return None
        states, actions, rewards, after, masks, done = zip(*self.rng.sample(self.buffer, c["batch"]))
        y = self.targets(rewards, after, masks, done)
        predicted = self.online(self.tensor(states)).gather(1,self.tensor(actions,torch.long)[:,None])
        loss = nn.functional.smooth_l1_loss(predicted.flatten(), y)
        self.optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(self.online.parameters(), c["clip"], error_if_nonfinite=True)
        self.optimizer.step()
        self.updates += 1
        if self.updates % c["sync"] == 0:
            self.target.load_state_dict(self.online.state_dict())
        return loss.item()

    def state(self):
        return dict(online=self.online.state_dict(), target=self.target.state_dict(),
                    optimizer=self.optimizer.state_dict(), buffer=list(self.buffer), rng=self.rng.getstate(),
                    updates=self.updates, initial=self.initial)

    def restore(self, data):
        self.online.load_state_dict(data["online"])
        self.target.load_state_dict(data["target"])
        self.optimizer.load_state_dict(data["optimizer"])
        self.buffer.clear()
        self.buffer.extend(data["buffer"])
        self.rng.setstate(data["rng"])
        self.updates, self.initial = data["updates"], data["initial"]


def agents(config, device):
    return {j: Agent(config, config["seed"]+i, device) for i,j in enumerate(AGENTS)}


def save(path, config, team, episode, epsilon, history):
    temp = path.with_suffix(".tmp")
    torch.save(dict(version=1, config=config, episode=episode, epsilon=epsilon, history=history,
                    agents={j:a.state() for j,a in team.items()}), temp)
    temp.replace(path)


def load(path, device="cpu", *, inference=False):
    if not path or not Path(path).is_file():
        raise FileNotFoundError("MADQN checkpoint bulunamadı. --model yolunu denetleyin.")
    data = torch.load(path, map_location="cpu", weights_only=True)
    versions = (1,"madqn-policy-v1") if inference else (1,)
    if data.get("version") not in versions or set(data["agents"]) != set(AGENTS):
        raise ValueError("Uyumsuz MADQN checkpoint")
    team = agents(data["config"], device)
    for j,a in team.items():
        if inference:
            a.online.load_state_dict(data["agents"][j]["online"])
        else:
            a.restore(data["agents"][j])
    return data, team
