"""QMIX ve MAPPO eğitimleri. Girdiler ve SUMO takvimi MADQN ile ortaktır."""
import argparse
from contextlib import closing, redirect_stdout
import csv
import json
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter

from pilot import ROOT
from scenario import prepare_scenario, new_folder
from rl.dqn import device_for, torch
from rl.env import AGENTS, PLANS, Corridor
from rl.mappo import MAPPO
from rl.networks import Local,vector
from rl.qmix import QMIX
from rl.train import demand_path, snapshot, validate

TYPES = dict(qmix=QMIX,mappo=MAPPO)


def config(name):
    return json.loads((ROOT/f"config/{name}.json").read_text())


def create(c,device="cpu"):
    validate(dict(c,capacity=c.get("capacity",12*c.get("rollout_episodes",1)),
                  epsilon=c.get("epsilon",1.),floor=c.get("floor",.05),decay=1.,sync=c.get("sync",1)))
    if c["algorithm"]=="mappo" and (c["rollout_episodes"]<2 or c["epochs"]<2 or
                                    12*c["rollout_episodes"]%c["batch"]):
        raise ValueError("MAPPO için tam minibatch ve en az iki bölüm ile iki epoch gerekli")
    if set(c["train"]) & {511,512} or c["seed"] in set(c["validation"])|{511,512}:
        raise ValueError("Doğrulama tohumu eğitimde kullanılamaz")
    if not (0 < c["lr"] and 0 < c["clip"] and 0 <= c["gamma"] <= 1 and c["hidden"]>0):
        raise ValueError("Geçersiz öğrenme parametreleri")
    if c["algorithm"]=="mappo" and not (0<=c["gae_lambda"]<=1 and 0<c["clip_ratio"]<1
                                        and c["entropy_coef"]>=0 and c["value_coef"]>0):
        raise ValueError("Geçersiz PPO parametreleri")
    torch.manual_seed(c["seed"])
    model = TYPES[c["algorithm"]](c,device)
    model.initial = [vector(m) for m in [*model.local.heads,model.central]]
    return model


def save(path,model,history):
    tmp = path.with_suffix(".tmp")
    torch.save(dict(format="team-v1",config=model.c,episode=history[-1]["episode"],history=history,
                    initial=model.initial,weights=model.state_dict(),optimizer=model.optimizer.state_dict(),
                    updates=model.updates,memory=model.memory(),cpu_rng=torch.get_rng_state(),
                    gpu_rng=torch.cuda.get_rng_state() if model.device=="cuda" else None),tmp)
    tmp.replace(path)


def load(path,name,device="cpu",resume=False):
    if not path or not Path(path).is_file():
        raise FileNotFoundError(f"{name.upper()} için --model ile mevcut bir checkpoint belirtin")
    d = torch.load(path,map_location="cpu",weights_only=True)
    formats = ("team-v1",) if resume else ("team-v1","team-policy-v1")
    if d.get("format") not in formats or d["config"]["algorithm"]!=name:
        raise ValueError(f"Beklenen model {name.upper()}")
    if not resume:
        # Dağıtık yürütmede yalnız aktörler veya yerel fayda ağları kurulur.
        with torch.random.fork_rng(devices=[]):
            local = Local(d["config"]["hidden"],name=="mappo")
        local.load_state_dict({k[6:]:v for k,v in d["weights"].items() if k.startswith("local.")})
        return d,local.to(device).eval()
    model = create(d["config"],device)
    model.load_state_dict(d["weights"])
    model.optimizer.load_state_dict(d["optimizer"])
    model.updates,model.initial = d["updates"],d["initial"]
    model.restore(d["memory"])
    torch.set_rng_state(d["cpu_rng"])
    if device=="cuda" and d["gpu_rng"] is not None:
        torch.cuda.set_rng_state(d["gpu_rng"])
    return d,model


def ordered(mapping):
    return tuple(mapping[j] for j in AGENTS)


def episode(model,i,tmp):
    c = model.c
    names = c["scenarios"]
    name = names[i%len(names)]
    seed = c["train"][i//len(names)%len(c["train"])]
    base = json.loads((ROOT/"config/pilot.json").read_text())
    settings,folder = prepare_scenario(dict(base,seed=seed),demand_path(name),tmp)
    logs,estimates = [],[]
    with closing(Corridor(c["reward"],fast=True)) as env:
        obs,info = env.reset(settings,folder)
        while True:
            masks = ordered(info["masks"])
            actions,scores,extra = model.act(ordered(obs),masks)
            estimates.append(scores)
            after,local,end,cut,nxt = env.step(dict(zip(AGENTS,actions)))
            logs.extend(model.add(dict(obs=ordered(obs),state=info["state"],masks=masks,actions=actions,
                       reward=nxt["team"],after=ordered(after),next_state=nxt["state"],
                       next_masks=ordered(nxt["masks"]),end=end,cut=cut,**extra)))
            obs,info = after,nxt
            if end or cut:
                break
    data = dict(episode=i+1,scenario=name,seed=seed,updates=model.updates,
                team_reward=mean(r["reward"] for r in env.records),
                central_l2=(vector(model.central)-model.initial[-1]).norm().item())
    if isinstance(model,QMIX):
        data.update(epsilon=model.epsilon,target_updates=model.updates//c["sync"])
    if logs:
        data.update({k:mean(r[k] for r in logs) for k in logs[0]})
    rows = []
    for idx,j in enumerate(AGENTS):
        a = [r for r in env.records if r["junction"]==j]
        row = dict(data,agent=j,local_l2=(vector(model.local.heads[idx])-model.initial[idx]).norm().item(),
                   reward=mean(r["reward"] for r in a),changes=sum(r["changed"] for r in a))
        for k,p in enumerate(PLANS):
            row[p] = sum(r["actual"]==p for r in a)
            prefix = "q_" if isinstance(model,QMIX) else "prob_"
            row[prefix+p] = mean(x[idx][k] for x in estimates)
        rows.append(row)
    return rows


def curve(folder,rows):
    metrics = ("td_loss","epsilon") if "epsilon" in rows[0] else ("critic_loss","entropy")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 540">',
           '<rect width="100%" height="100%" fill="white"/>']
    for j,k in enumerate(("team_reward",*metrics)):
        pairs = [(int(r["episode"]),float(r[k])) for r in rows if r["agent"]=="K1" and r.get(k)]
        if not pairs:
            continue
        top = j*175+38
        lo,hi = min(y for x,y in pairs),max(y for x,y in pairs)
        points = [(90+630*(x-1)/max(1,int(rows[-1]["episode"])-1),
                   top+102*(hi-y)/max(1e-10,hi-lo)) for x,y in pairs]
        line = " ".join(f"{x:.2f},{y:.2f}" for x,y in points)
        svg += [f'<text x="90" y="{top-15}">{folder.name} / {k}</text>',
                f'<text x="8" y="{top+5}">{hi:.4f}</text>',
                f'<text x="8" y="{top+105}">{lo:.4f}</text>',
                f'<path d="M90 {top}v102h630" fill="none" stroke="#8297a3"/>',
                f'<polyline points="{line}" stroke="#00796b" stroke-width="2" fill="none"/>',
                f'<text x="90" y="{top+125}">1</text>',
                f'<text x="635" y="{top+125}">Bölüm {rows[-1]["episode"]}</text>']
        if len(points)==1:
            svg.append(f'<circle cx="{points[0][0]}" cy="{points[0][1]}" r="4"/>')
    (folder/"curve.svg").write_text("\n".join(svg+["</svg>"]),encoding="utf8")


def train(name,device,output=None,n=None,resume=None,cfg=None,*,recoverable=False):
    torch.set_num_threads(1)
    if resume:
        d,model = load(resume,name,device,True)
        history,start = d["history"],d["episode"]
    else:
        c = json.loads(cfg.read_text()) if cfg else config(name)
        if c["algorithm"]!=name:
            raise ValueError("Yapılandırma farklı algoritmaya ait")
        model = create(c,device)
        history,start = [],0
    c = model.c
    n = c["episodes"] if n is None else n
    if n<=start or n*12<c["batch"] or (name=="mappo" and n<c["rollout_episodes"]):
        raise ValueError("Güncelleme için bölüm sayısı yetersiz")
    out = output or new_folder(ROOT/"outputs/rl"/name)
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()) and not (recoverable and
            (not resume and not (out/"last.pt").exists() or
             resume and resume.resolve()==(out/"last.pt").resolve())):
        raise FileExistsError("Boş bir eğitim klasörü seçin")
    (out/"config.json").write_text(json.dumps(c,indent=2))
    begin = perf_counter()
    print(out,device,flush=True)
    for i in range(start,n):
        t = perf_counter()
        with TemporaryDirectory() as tmp,(out/"sumo.log").open("a",encoding="utf8") as log:
            with redirect_stdout(log):
                rows = episode(model,i,Path(tmp))
        elapsed = perf_counter()-t
        history.extend(dict(r,seconds=elapsed,device=device) for r in rows)
        if recoverable or i+1==n:
            save(out/"last.pt",model,history)
        if (i+1)%c["checkpoint_every"]==0:
            if recoverable:
                snapshot(out/"last.pt",out/f"episode_{i+1}.pt")
            else:
                save(out/f"episode_{i+1}.pt",model,history)
        with (out/"learning.csv").open("w",newline="") as f:
            writer = csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in history for k in r)))
            writer.writeheader()
            writer.writerows(history)
        total = perf_counter()-begin
        print(f"{name} {i+1}/{n} updates={model.updates} total={total:.2f}s "
              f"ETA={total*(n-i-1)/(i+1-start):.1f}s team={rows[0]['team_reward']:.3f}",flush=True)
    (out/"runtime.json").write_text(json.dumps(dict(seconds=total,start=start,end=n)))
    curve(out,history)
    return out


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("algorithm",choices=TYPES)
    parser.add_argument("--device",choices=["cpu","cuda","auto"],default="cpu")
    parser.add_argument("--episodes",type=int)
    parser.add_argument("--output",type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--config",type=Path)
    group.add_argument("--resume",type=Path)
    a = parser.parse_args()
    train(a.algorithm,device_for(a.device),a.output,a.episodes,a.resume,a.config)
