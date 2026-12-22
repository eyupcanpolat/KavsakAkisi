"""Dağıtık karar için her kavşağa ayrı yerel ağ."""
import torch
from torch import nn
from rl.env import AGENTS, DIM, PLANS

N = len(AGENTS)
GLOBAL = N * DIM


def mlp(inputs, width, outputs, activation=nn.ReLU):
    return nn.Sequential(nn.Linear(inputs,width), activation(), nn.Linear(width,width),
                         activation(), nn.Linear(width,outputs))


class Local(nn.Module):
    def __init__(self, width, categorical=False):
        super().__init__()
        act = nn.Tanh if categorical else nn.ReLU
        self.heads = nn.ModuleList(mlp(DIM,width,len(PLANS),act) for _ in AGENTS)
        self.categorical = categorical

    def forward(self, obs):
        return torch.stack([net(obs[...,i,:]) for i,net in enumerate(self.heads)],dim=-2)

    @torch.no_grad()
    def decide(self, j, obs, mask):
        if not any(mask):
            raise ValueError("Geçerli aksiyon yok")
        net = self.heads[AGENTS.index(j)]
        x = torch.tensor(obs,device=next(net.parameters()).device,dtype=torch.float32)
        z = net(x).masked_fill(~torch.tensor(mask,device=x.device,dtype=torch.bool),-torch.inf)
        return z.argmax().item(), (z.softmax(-1) if self.categorical else z).tolist()


def vector(module):
    return nn.utils.parameters_to_vector(module.parameters()).detach().cpu()


def gradient(module, limit):
    return nn.utils.clip_grad_norm_(module.parameters(),limit,error_if_nonfinite=True).item()


def batch(records, device):
    return {k:torch.tensor([r[k] for r in records],device=device) for k in records[0]}
