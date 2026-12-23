"""Başsız SUMO eğitim döngüsü. Her bölüm sonunda kurtarılabilir kayıt."""
import argparse
import contextlib
import csv
import json
import time
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
import shutil

from pilot import ROOT
from scenario import new_folder, prepare_scenario
from rl.dqn import agents, device_for, load, save, torch
from rl.env import Corridor, PLANS

FINAL = {101,202,303}
DEFAULT = ROOT/"config/madqn.json"


DIAGNOSTICS = ("main","side","balanced","switch","burst","low")


def demand_path(name):
    return ROOT/"config"/("diagnostics" if name in DIAGNOSTICS else "scenarios")/(name+".json")


def next_epsilon(c, epsilon):
    if "explore_episodes" in c:
        return max(c["floor"],epsilon-(c["epsilon"]-c["floor"])/(12*c["explore_episodes"]))
    return max(c["floor"],epsilon*c["decay"])


def snapshot(source, target):
    temp = target.with_suffix(".tmp")
    shutil.copyfile(source,temp)
    temp.replace(target)


def validate(c):
    train, validation = set(c["train"]), set(c["validation"])
    if not train or not validation or train & validation or (train | validation | {c["seed"]}) & FINAL:
        raise ValueError("Eğitim, doğrulama ve nihai tohumlar ayrılmalı")
    if c.get("explore_episodes",1) <= 0 or c.get("checkpoint_every",10) <= 0:
        raise ValueError("Keşif ve kayıt aralığı pozitif olmalı")
    if not 1 <= c["batch"] <= c["capacity"] or not 0 < c["sync"]:
        raise ValueError("Geçersiz batch, kapasite veya hedef güncelleme aralığı")
    if not c["scenarios"] or not set(c["scenarios"]) <= {"S1","S2","S3",*DIAGNOSTICS}:
        raise ValueError("Geçersiz senaryo")
    if not 0 < c["floor"] <= c["epsilon"] <= 1 or not 0 < c["decay"] <= 1:
        raise ValueError("Keşif yapılandırması geçersiz")


def episode(c, team, index, epsilon, directory):
    names = c["scenarios"]
    name = names[index % len(names)]
    seed = c["train"][index // len(names) % len(c["train"])]
    base = json.loads((ROOT/"config/pilot.json").read_text())
    config, folder = prepare_scenario(dict(base,seed=seed), demand_path(name), directory)
    env = Corridor(c["reward"],fast=c.get("fast",False))
    qs = {j:[] for j in team}
    losses = {j:[] for j in team}
    start_eps = epsilon
    with contextlib.closing(env):
        obs, info = env.reset(config, folder)
        while True:
            with torch.no_grad():
                for j,a in team.items():
                    qs[j].append(a.online(a.tensor(obs[j])).tolist())
            actions = {j:a.choose(obs[j],info["masks"][j],epsilon) for j,a in team.items()}
            after, scores, terminated, truncated, info = env.step(actions)
            done = terminated or truncated
            for j,a in team.items():
                a.buffer.append((obs[j],actions[j],scores[j],after[j],info["masks"][j],done))
                loss = a.update()
                if loss is not None:
                    losses[j].append(loss)
            obs = after
            epsilon = next_epsilon(c,epsilon)
            if done:
                break
    rows = []
    for j,a in team.items():
        samples = [r for r in env.records if r["junction"] == j]
        rows.append(dict(episode=index+1, scenario=name, seed=seed, agent=j,
                         epsilon_start=start_eps, epsilon=epsilon, updates=a.updates,
                         delta_l2=(a.vector()-a.initial).norm().item(),
                         loss=mean(losses[j]) if losses[j] else None,
                         **{"q_"+p:mean(x[i] for x in qs[j]) for i,p in enumerate(PLANS)},
                         **{p:sum(r["selected"]==p for r in samples) for p in PLANS},
                         **{k:mean(r[k] for r in samples) for k in
                            ("reward","queue","stopped_fraction","starved","exits","changed","side_queue","main_delay","side_delay","main_in","side_in","reverse_in",
                             "queue_cost","delay_cost","main_cost","side_cost","tail_cost","flow_gain","change_cost")}))
    return rows, epsilon


def train(n, device, config=DEFAULT, resume=None, output=None):
    torch.set_num_threads(1)
    if resume:
        data, team = load(resume, device)
        c, start, epsilon, history = (data[k] for k in ("config","episode","epsilon","history"))
    else:
        c = json.loads(config.read_text())
        start, epsilon, history = 0, c["epsilon"], []
        team = agents(c,device)
    validate(c)
    if n <= start or n*12 < c["batch"]:
        raise ValueError("Hedef bölüm sayısı ilerleme ve en az bir güncelleme sağlamalı")
    out = output or new_folder(ROOT/"outputs/rl")
    out.mkdir(parents=True, exist_ok=True)
    if (out/"last.pt").exists() and (not resume or resume.resolve() != (out/"last.pt").resolve()):
        raise FileExistsError("Bu dizinde başka eğitim var")
    print(out, device, flush=True)
    (out/"config.json").write_text(json.dumps(c,indent=2))
    begin = time.perf_counter()
    for i in range(start,n):
        t = time.perf_counter()
        with TemporaryDirectory() as temp, (out/"sumo.log").open("a",encoding="utf8") as log:
            with contextlib.redirect_stdout(log):
                rows, epsilon = episode(c, team, i, epsilon, Path(temp))
        elapsed = time.perf_counter()-t
        history.extend(dict(row, seconds=elapsed, device=device) for row in rows)
        save(out/"last.pt",c,team,i+1,epsilon,history)
        if (i+1) % c.get("checkpoint_every",10) == 0:
            snapshot(out/"last.pt",out/f"episode_{i+1}.pt")
        with (out/"learning.csv").open("w",newline="") as f:
            writer = csv.DictWriter(f,fieldnames=history[-1])
            writer.writeheader()
            writer.writerows(history)
        total = time.perf_counter()-begin
        print(f"{i+1}/{n} {elapsed:.2f}s total={total:.2f}s ETA={total*(n-i-1)/(i+1-start):.1f}s "
              f"eps={epsilon:.3f} reward={mean(r['reward'] for r in rows):.3f} "
              f"updates={[r['updates'] for r in rows]}", flush=True)
    (out/"runtime.json").write_text(json.dumps(dict(seconds=total, start=start, end=n)))
    return out


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--episodes",type=int,required=True)
    p.add_argument("--device",choices=["cpu","cuda","auto"],default="cpu")
    p.add_argument("--output",type=Path)
    sources = p.add_mutually_exclusive_group()
    sources.add_argument("--config",type=Path,default=DEFAULT)
    sources.add_argument("--resume",type=Path)
    args = p.parse_args()
    train(args.episodes,device_for(args.device),args.config,args.resume,args.output)
