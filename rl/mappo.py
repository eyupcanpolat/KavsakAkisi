"""Ayrı yerel aktörler, merkezi takım değeri ve eşzamanlı PPO."""
import torch
from torch import nn
from torch.distributions import Categorical
from rl.networks import Local, GLOBAL, mlp, batch, gradient


def distribution(logits, masks):
    if not masks.any(-1).all():
        raise ValueError("Geçerli aksiyon yok")
    return Categorical(logits=logits.masked_fill(~masks,-torch.inf))


def gae(rewards, values, next_values, end, cut, gamma, lam):
    # Süre sınırında geçerli bir devam durumu varsa bootstrap yapılabilir.
    # Yeni bölümün avantajı önceki bölüme asla taşınmaz.
    delta = rewards + gamma*next_values.masked_fill(end,0.) - values
    out = torch.empty_like(delta)
    carry = 0.
    for i in reversed(range(len(delta))):
        carry = delta[i]+gamma*lam*(~(end[i]|cut[i]))*carry
        out[i] = carry
    return out,out+values


def surrogate(logp, old, advantage, clip):
    ratio = (logp-old).exp()
    objective = torch.minimum(ratio*advantage,ratio.clamp(1-clip,1+clip)*advantage)
    return -objective.mean(),ratio


class MAPPO(nn.Module):
    def __init__(self,c,device):
        super().__init__()
        self.c,self.device = c,device
        self.local = Local(c["hidden"],categorical=True)
        self.central = mlp(GLOBAL,c["hidden"],1,nn.Tanh)
        self.to(device)
        self.optimizer = torch.optim.Adam(self.parameters(),lr=c["lr"],eps=1e-5)
        self.rollout = []
        self.updates = 0

    @torch.no_grad()
    def act(self,obs,masks):
        d = distribution(self.local(torch.tensor(obs,device=self.device)),torch.tensor(masks,device=self.device))
        a = d.sample()
        return a.tolist(),d.probs.tolist(),dict(old=d.log_prob(a).tolist())

    def add(self,row):
        self.rollout.append(row)
        if len(self.rollout)<12*self.c["rollout_episodes"]:
            return []
        logs = self.update()
        self.rollout.clear()
        return logs

    def update(self):
        c = self.c
        b = batch(self.rollout,self.device)
        with torch.no_grad():
            v = self.central(b["state"]).flatten()
            nxt = self.central(b["next_state"]).flatten()
            # Koridorun son tam çevriminde geçerli eylem yok, kalan süre kontrol edilemez.
            nxt = nxt.masked_fill(~b["next_masks"].any(-1).all(-1),0.)
            adv,returns = gae(b["reward"],v,nxt,b["end"],b["cut"],c["gamma"],c["gae_lambda"])
            avg,std = adv.mean(),adv.std(unbiased=False)
            normalized = (adv-avg)/(std+1e-8)
        logs = []
        entropy_coef = c["entropy_coef"]
        if "entropy_decay_updates" in c:
            progress = min(1., self.updates / c["entropy_decay_updates"])
            entropy_coef += progress * (c["entropy_floor"] - entropy_coef)
        for _ in range(c["epochs"]):
            for i in torch.randperm(len(self.rollout),device=self.device).split(c["batch"]):
                dist = distribution(self.local(b["obs"][i]),b["masks"][i])
                logp = dist.log_prob(b["actions"][i])
                actor,ratio = surrogate(logp,b["old"][i],normalized[i,None],c["clip_ratio"])
                value_loss = (self.central(b["state"][i]).flatten()-returns[i]).square().mean()
                entropy = dist.entropy().mean()
                loss = actor+c["value_coef"]*value_loss-entropy_coef*entropy
                self.optimizer.zero_grad(set_to_none=True)
                loss.backward()
                g1 = gradient(self.local,c["clip"])
                g2 = gradient(self.central,c["clip"])
                self.optimizer.step()
                self.updates += 1
                with torch.no_grad():
                    logs.append(dict(actor_loss=actor.item(),critic_loss=value_loss.item(),
                        entropy=entropy.item(),approx_kl=((ratio-1)-(logp-b["old"][i])).mean().item(),
                        clip_fraction=((ratio-1).abs()>c["clip_ratio"]).float().mean().item(),
                        adv_mean=avg.item(),adv_std=std.item(),actor_grad=g1,critic_grad=g2))
                    if "entropy_decay_updates" in c:
                        logs[-1]["entropy_coef"] = entropy_coef
        return logs

    def memory(self):
        return dict(rollout=self.rollout)

    def restore(self,d):
        self.rollout=list(d["rollout"])
