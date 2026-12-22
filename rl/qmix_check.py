"""Eski gerçek geçişler üzerinde çevrimdışı gradyan denetimi. Pilot modeli üretmez."""
from statistics import mean
from rl.dqn import load, torch
from rl.env import AGENTS
from rl.networks import vector
from rl.team import create, config
from rl.validation import BASE


def check():
    torch.set_num_threads(1)
    data,team = load(BASE/"pilot100/episode_10.pt")
    c = config("qmix")
    if data["episode"]!=10 or any(c[k]!=data["config"][k] for k in ("train","scenarios","reward")):
        raise ValueError("Uyumsuz MADQN kaydı")
    model = create(c)
    logs = []
    for t,items in enumerate(zip(*(team[j].buffer for j in AGENTS),strict=True)):
        obs,actions,rewards,after,masks,done = zip(*items)
        if any(stop!=((t+1)%12==0) for stop in done):
            raise ValueError("Eşleşmeyen çevrim")
        if t%12 and (obs!=previous or not all(m[a] for m,a in zip(valid,actions))):
            raise ValueError("Geçiş sürekliliği")
        previous,valid = after,masks
        logs.extend(model.add(dict(obs=obs,state=sum(obs,()),actions=actions,reward=sum(rewards)/3,
                    after=after,next_state=sum(after,()),next_masks=masks,end=False,cut=done[0])))
    delta = [(vector(m)-v).norm().item() for m,v in zip([*model.local.heads,model.central],model.initial)]
    if len(model.replay)!=120 or not all(v>0 for v in delta):
        raise RuntimeError("Beklenen gradyan değişimi yok")
    print(dict(transitions=len(model.replay),updates=model.updates,delta=delta,
               **{key:mean(row[key] for row in logs) for key in logs[0]}))


if __name__=="__main__":
    check()
