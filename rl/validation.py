"""Eşlenmiş ölçümler. Önceden belirlenen sıralama docs/madqn-protocol.md içinde."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing, redirect_stdout
from functools import lru_cache
import json
import math
import time
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from metrics import mean as measured_mean, throughput
from pilot import ROOT, SUMO_DIR
from scenario import prepare_scenario
from rl.ablate import ARMS
from rl.analysis import write_csv, audit
from rl.dqn import load, torch
from rl.env import AGENTS, PLANS, Corridor
from rl.study import BASE, SEEDS, OFFICIAL, DIAGNOSTICS, METHODS, digest, demand_path

OUT = BASE/"validation100"
CASES = [(name,seed) for name in OFFICIAL for seed in SEEDS]
EXTRA = [(name,seed) for name in DIAGNOSTICS for seed in SEEDS]
CHECKS = tuple(f"ep{i}" for i in range(10,101,10))


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def cost(row):
    wait, side, p95 = (row[k] for k in ("wait", "side", "p95"))
    if None in (wait, side, p95):
        return None
    return .6*wait+.25*side+.15*p95


def rank(rows):
    if {(r["name"],r["seed"]) for r in rows}!=set(CASES) or len(rows)!=len(CASES):
        raise ValueError("Altı eşleşen koşu gerekli")
    scores = list(map(cost, rows))
    return (sum(r["teleports"] for r in rows),sum(r["unfinished"] for r in rows),
            math.inf if None in scores else mean(scores))


def trip_metrics(path,planned,active):
    groups = [[],[]]
    observed, arrivals, emissions = [], [], []
    for t in ET.parse(path).findall("tripinfo"):
        if float(t.get("depart"))<0:
            continue
        w = float(t.get("waitingTime"))
        observed.append(w)
        emissions.append(float(t.find("emissions").get("CO2_abs")))
        if float(t.get("arrival"))>=0:
            arrivals.append(float(t.get("arrival")))
            side = t.get("id").removeprefix("extra.").split(".")[0] in ("newton","studio","damm")
            groups[int(side)].append(w)
    completed = sorted(groups[0]+groups[1])
    return dict(wait=measured_mean(completed), main=measured_mean(groups[0]), side=measured_mean(groups[1]),
                p95=completed[math.ceil(.95*len(completed))-1] if completed else None,
                observed=measured_mean(observed),
                not_departed=planned-len(observed), unfinished=planned-len(completed),
                throughput=throughput(arrivals,0,active)["veh_h"],co2=sum(emissions)/1e6,
                observed_total=sum(observed))


def model_path(method):
    if method in ARMS:
        return BASE/"ablation"/method/"last.pt"
    if method in CHECKS:
        return BASE/"pilot100"/f"episode_{int(method[2:])}.pt"
    if method in ("pilot12","pilot50"):
        return BASE/method/"last.pt"


@lru_cache(maxsize=4)
def networks(method):
    path = model_path(method)
    if path is None:
        return read(ROOT/"config/madqn.json")["reward"],None,None
    d, team = load(path)
    expected = 18 if method in ARMS else int(method[2:]) if method in CHECKS else int(method[5:])
    if d["episode"] != expected:
        raise ValueError(f"{method} beklenen bölüm {expected}")
    if set(d["config"]["train"]) & (set(SEEDS)|{101,202,303}):
        raise ValueError("Tohum ayrımı")
    for agent in team.values():
        agent.online.eval()
    return d["config"]["reward"],team,digest(path)


def simulate(method,c,f,policy=None):
    if policy is None:
        weights,team,model = networks(method)
    else:
        weights,local,model = policy
        team = None
    records = []
    with closing(Corridor(weights,fast=True)) as env, torch.no_grad():
        obs,info = env.reset(c,f)
        while True:
            choices, details = {}, {}
            for j in AGENTS:
                mask = info["masks"][j]
                q = None
                if policy is not None:
                    choices[j],q = local.decide(j,obs[j],mask)
                elif team:
                    agent = team[j]
                    q = agent.online(agent.tensor(obs[j])).tolist()
                    choices[j] = agent.choose(obs[j],mask)
                else:
                    choices[j] = PLANS.index("fixed" if method=="balanced" else method)
                details[j] = dict(mask=mask,q=q,obs=obs[j])
            obs,_,term,trunc,info = env.step(choices)
            for r in env.records[-3:]:
                records.append(dict(r,**details[r["junction"]]))
            if term or trunc:
                break
    audit(dict(method="network",decisions=records))
    if policy is not None and local.categorical:
        for r in records:
            r["probabilities"] = r.pop("q")
    active = c["demand"]["demand_seconds"]
    return dict(**trip_metrics(f/"trips.xml",c["planned"],active),queue=env.queue_sum/(3*active),
                teleports=env.teleports,decisions=records,model=model)


def archived(n,s,m):
    return read(BASE/"study"/f"{n}-{s}-{m}.json")


def check_input(c,f,n,s):
    ids = dict(network=digest(SUMO_DIR/c["network"]), routes=digest(f/c["routes"]),
               config=digest(f/"config.json"))
    for m in METHODS:
        a = archived(n,s,m)
        if any(a[k]!=v for k,v in ids.items()) or a["model"]!=networks(m)[2]:
            raise ValueError((n,s,m,"girdiler değişmiş"))
    return ids


def check_archive(r,a):
    old = a["summary"]
    for key,k in dict(wait="mean_waiting_s",co2="co2_total_kg",queue="mean_queue_vehicles",
                      throughput="active_veh_h",unfinished="unfinished",teleports="teleports").items():
        if not math.isclose(r[key],old[k],abs_tol=1e-7):
            raise ValueError((a["name"],a["seed"],a["method"],key,r[key],old[k]))
    for k in ("side","main"):
        if not math.isclose(r[k],a[k+"_wait"]):
            raise ValueError(k)


def store(path,obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj,allow_nan=False),encoding="utf8")
    tmp.replace(path)


def run_job(args):
    n,s,m = args
    torch.set_num_threads(1)
    out = OUT/f"{n}-{s}-{m}.json"
    with TemporaryDirectory() as tmp, (OUT/(out.stem+".log")).open("w",encoding="utf8") as log, redirect_stdout(log):
        c,f = prepare_scenario(dict(read(ROOT/"config/pilot.json"),seed=s),demand_path(n),Path(tmp))
        ids = check_input(c,f,n,s)
        if m=="legacy":
            # Aynı saniyelik yol izini paylaşan yöntemlerde tek dağılım yeterli.
            cached = {}
            for path in (ROOT/"outputs/experiments").glob(f"*/{n}/seed_{s}/*/trips.xml"):
                if (path.parent/"junctions.csv").exists() and digest(path.parent/"config.json")==ids["config"] and digest(path.parent/c["routes"])==ids["routes"]:
                    cached[digest(path.parent/"junctions.csv")] = path
            seen, results = {}, {}
            for name in ("balanced","fixed","main","side","pilot12","pilot50"):
                a = archived(n,s,name)
                trace = a["trace"]
                if trace not in seen:
                    if trace in cached:
                        r = trip_metrics(cached[trace],c["planned"],c["demand"]["demand_seconds"])
                        r.update(queue=a["summary"]["mean_queue_vehicles"],teleports=a["summary"]["teleports"],
                                 source=str(cached[trace].relative_to(ROOT)))
                    else:
                        cfg,folder = prepare_scenario(dict(read(ROOT/"config/pilot.json"),seed=s),demand_path(n),Path(tmp))
                        r = simulate(name,cfg,folder)
                        if [x["actual"] for x in r.pop("decisions")] != [x["actual"] for x in a["decisions"]]:
                            raise ValueError("Farklı karar")
                        r["source"]="distribution"
                        r.pop("model")
                    seen[trace]=r
                check_archive(seen[trace],a)
                results[name]=dict(seen[trace],trace=trace)
            store(out,dict(name=n,seed=s,results=results,**ids))
        else:
            result = simulate(m,c,f)
            store(out,dict(name=n,seed=s,method=m,**ids,**result))
    return out.name


def results(method, cases=CASES):
    return [read(OUT/f"{n}-{s}-{method}.json") for n,s in cases]


def ranking(methods):
    rows = []
    for m in methods:
        runs = results(m)
        expected = digest(model_path(m))
        for r in runs:
            origin = archived(r["name"],r["seed"],"fixed")
            if r["model"]!=expected or any(r[k]!=origin[k] for k in ("config","network","routes")):
                raise ValueError("Eski veya uyumsuz doğrulama kaydı")
        t,u,k = rank(runs)
        rows.append(dict(method=m,teleports=t,unfinished=u,cost=k,
                         **{field:mean(r[field] for r in runs)
                            for field in ("wait","side","main","p95","queue","co2","throughput")}))
    return sorted(rows,key=lambda r:(r["teleports"],r["unfinished"],r["cost"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=("legacy","ablation","selection","extra"))
    parser.add_argument("--follow",action="store_true",help="Eğitim sürerken ara kayıtları sırayla bekle")
    parser.add_argument("--workers",type=int,default=3)
    args = parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    methods = dict(legacy=["legacy"],ablation=list(ARMS),selection=CHECKS).get(args.mode)
    if args.mode=="extra":
        methods = list(dict.fromkeys([ranking(CHECKS)[0]["method"],"ep100"]))
    jobs = [(n,s,m) for m in methods for n,s in (EXTRA if args.mode=="extra" else CASES)
            if not (OUT/f"{n}-{s}-{m}.json").exists()]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        i = 0
        for m in methods:
            if args.follow and m in CHECKS:
                stop = time.monotonic()+900
                while not model_path(m).exists():
                    if time.monotonic()>stop:
                        raise TimeoutError(m)
                    time.sleep(2)
                time.sleep(1)
            for key in pool.map(run_job,[job for job in jobs if job[2]==m]):
                i += 1
                print(i,len(jobs),key,flush=True)
    if args.mode in ("ablation","selection"):
        rows=ranking(methods)
        write_csv(OUT/(args.mode+".csv"),rows)
        print(rows[0])


if __name__=="__main__":
    main()
