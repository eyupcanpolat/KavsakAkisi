"""Eşleşmiş, keşifsiz politikalar. Veriler resmi deney arşivinden ayrı tutulur."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing, redirect_stdout
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import pilot
from metrics import save_summary
from scenario import prepare_scenario
from rl.dqn import load, torch
from rl.env import AGENTS, PLANS, Corridor
from rl.train import DIAGNOSTICS, demand_path

ROOT = pilot.ROOT
BASE = ROOT/"outputs/rl"
OFFICIAL = ("S1","S2","S3")
METHODS = ("fixed","balanced","main","side","pilot12","pilot50")
SEEDS = (511,512)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=2)
def policy(name):
    path = BASE/name/"last.pt"
    data, team = load(path)
    if data["episode"] != int(name[5:]) or set(data["config"]["train"]) & set(SEEDS):
        raise ValueError("Eksik eğitim veya tohum sızıntısı")
    for agent in team.values():
        agent.online.eval()
    return data["config"]["reward"], team, digest(path)


def roll(config, folder, method):
    if method == "fixed":
        pilot.run(config,folder)
        return [], None
    if method.startswith("pilot"):
        weights, team, model = policy(method)
    else:
        weights = json.loads((ROOT/"config/madqn.json").read_text())["reward"]
        team, model = None, None
    rows = []
    with closing(Corridor(weights)) as env, torch.no_grad():
        obs, info = env.reset(config, folder)
        while True:
            actions, decisions = {}, {}
            for j in AGENTS:
                mask = info["masks"][j]
                if team:
                    a = team[j]
                    q = a.online(a.tensor(obs[j])).tolist()
                    action = a.choose(obs[j],mask)
                else:
                    q = None
                    action = PLANS.index("fixed" if method=="balanced" else method)
                actions[j] = action
                decisions[j] = dict(obs=obs[j], q=q, mask=mask)
            obs, _, term, trunc, info = env.step(actions)
            for row in env.records[-3:]:
                j = row["junction"]
                if not (row["actual"] == PLANS[actions[j]] and row["verified"] and
                        row["checked_s"] == row["selected_s"]+1 and row["end_s"] == row["selected_s"]+90):
                    raise RuntimeError(row)
                rows.append(dict(row, **decisions[j]))
            if term or trunc:
                break
        _, arrived, departed, teleports = env.result
    save_summary(folder,config,arrived,departed,teleports)
    return rows, model


def measure(folder):
    trips = ET.parse(folder/"trips.xml").findall("tripinfo")
    times = {True:[], False:[]}
    for t in trips:
        if float(t.get("arrival")) >= 0:
            side = t.get("id").removeprefix("extra.").split(".")[0] in {"newton","studio","damm"}
            times[side].append(float(t.get("waitingTime")))
    return dict(side_wait=mean(times[True]) if times[True] else None,
                main_wait=mean(times[False]) if times[False] else None,
                side_completed=len(times[True]))


def job(args):
    name, seed, method, out = args
    torch.set_num_threads(1)
    base = json.loads((ROOT/"config/pilot.json").read_text())
    key = f"{name}-{seed}-{method}"
    with TemporaryDirectory() as temp, (out/(key+".log")).open("w",encoding="utf8") as log, redirect_stdout(log):
        c,f = prepare_scenario(dict(base,seed=seed), demand_path(name), Path(temp))
        rows, model = roll(c,f,method)
        result = dict(name=name,seed=seed,method=method,network=digest(pilot.SUMO_DIR/c["network"]),
                      config=digest(f/"config.json"),routes=digest(f/c["routes"]),model=model,
                      trace=digest(f/"junctions.csv"),summary=json.loads((f/"summary.json").read_text()),
                      decisions=rows,**measure(f))
        temp_path = out/(key+".tmp")
        temp_path.write_text(json.dumps(result,allow_nan=False),encoding="utf8")
        temp_path.replace(out/(key+".json"))
    return key


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=BASE/"study")
    parser.add_argument("--workers",type=int,default=2)
    parser.add_argument("--methods",choices=METHODS,nargs="+",default=METHODS)
    parser.add_argument("--cases",choices=OFFICIAL+DIAGNOSTICS,nargs="+",default=OFFICIAL+DIAGNOSTICS)
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    jobs = [(n,s,m,args.out) for n in args.cases for s in SEEDS for m in args.methods
            if not (args.out/f"{n}-{s}-{m}.json").exists()]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for i,key in enumerate(pool.map(job,jobs),1):
            print(i,len(jobs),key,flush=True)


if __name__ == "__main__":
    main()
