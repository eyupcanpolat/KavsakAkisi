"""QMIX. Ortak replay satırı tek bir çevrimin tüm ajanlarını taşır."""
from collections import deque
from copy import deepcopy
import random

import torch
from torch import nn
from torch.nn import functional as F
from rl.train import next_epsilon
from rl.networks import N, GLOBAL, Local, batch, gradient


class Mixer(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.width = width
        self.first = nn.Linear(GLOBAL,N*width)
        self.second = nn.Linear(GLOBAL,width)
        self.bias = nn.Linear(GLOBAL,width)
        self.value = nn.Sequential(nn.Linear(GLOBAL,width),nn.ReLU(),nn.Linear(width,1))

    def weights(self, state):
        # Softplus ve pozitif ölçekler, ELU ile birlikte monotonluk sağlar.
        w1 = F.softplus(self.first(state)).reshape(-1,N,self.width)/N**.5
        w2 = F.softplus(self.second(state)).unsqueeze(-1)/self.width**.5
        return w1,w2

    def forward(self, utilities, state):
        w1,w2 = self.weights(state)
        h = F.elu(torch.bmm(utilities[:,None,:],w1).squeeze(1)+self.bias(state))
        return torch.bmm(h[:,None,:],w2).flatten()+self.value(state).flatten()


def selected(values, actions):
    return values.gather(-1,actions.unsqueeze(-1)).squeeze(-1)


class QMIX(nn.Module):
    def __init__(self,c,device):
        super().__init__()
        self.c,self.device = c,device
        self.local = Local(c["hidden"])
        self.central = Mixer(c["mixing"])
        self.target_local = deepcopy(self.local).requires_grad_(False)
        self.target_mixer = deepcopy(self.central).requires_grad_(False)
        self.to(device)
        self.optimizer = torch.optim.Adam([*self.local.parameters(),*self.central.parameters()],lr=c["lr"])
        self.replay = deque(maxlen=c["capacity"])
        self.rng = random.Random(c["seed"])
        self.epsilon = c["epsilon"]
        self.updates = 0

    @torch.no_grad()
    def act(self, obs, masks):
        utilities = self.local(torch.tensor(obs,device=self.device))
        actions = []
        for q,m in zip(utilities,masks):
            valid = [i for i,v in enumerate(m) if v]
            if not valid:
                raise ValueError("Geçerli aksiyon yok")
            best = q.masked_fill(~torch.tensor(m,device=self.device),-torch.inf).argmax().item()
            actions.append(self.rng.choice(valid) if self.rng.random()<self.epsilon else best)
        return actions,utilities.tolist(),{}

    @torch.no_grad()
    def targets(self,b):
        # Aksiyon seçimi çevrimiçi ağdan, değeri hedef ağdan.
        online = self.local(b["after"]).masked_fill(~b["next_masks"],-torch.inf)
        best = online.argmax(-1)
        u = selected(self.target_local(b["after"]),best)
        future = self.target_mixer(u,b["next_state"])
        stop = b["end"] | b["cut"] | ~b["next_masks"].any(-1).all(-1)
        return b["reward"] + self.c["gamma"]*future.masked_fill(stop,0.)

    def add(self,row):
        self.replay.append(row)
        c = self.c
        self.epsilon = next_epsilon(c,self.epsilon)
        if len(self.replay)<c["batch"]:
            return []
        b = batch(self.rng.sample(self.replay,c["batch"]),self.device)
        pred = self.central(selected(self.local(b["obs"]),b["actions"]),b["state"])
        loss = F.smooth_l1_loss(pred,self.targets(b))
        self.optimizer.zero_grad(set_to_none=True)
        loss.backward()
        g1 = gradient(self.local,c["clip"])
        g2 = gradient(self.central,c["clip"])
        self.optimizer.step()
        self.updates += 1
        if self.updates%c["sync"]==0:
            self.target_local.load_state_dict(self.local.state_dict())
            self.target_mixer.load_state_dict(self.central.state_dict())
        return [dict(td_loss=loss.item(),q_total=pred.detach().mean().item(),
                     utility_grad=g1,mixer_grad=g2)]

    def memory(self):
        return dict(replay=list(self.replay),rng=self.rng.getstate(),epsilon=self.epsilon)

    def restore(self,d):
        self.replay.clear()
        self.replay.extend(d["replay"])
        self.rng.setstate(d["rng"])
        self.epsilon = d["epsilon"]
