"""Eşleştirilmiş doğrulama. Ek profiller sıralamaya girmez."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from scenario import prepare_scenario
from rl.team import TYPES, load, torch
from rl.validation import (ROOT, BASE, CASES, SEEDS, check_input, demand_path,
                           digest, read, simulate, rank, store, write_csv)

OUT = BASE/"team-study"
EXTRA = [(n,s) for n in ("switch","burst") for s in SEEDS]
STEPS = range(10,101,10)


@lru_cache(maxsize=2)
def policy(name,i):
    path = BASE/f"{name}100"/f"episode_{i}.pt"
    data,local = load(path,name)
    if data["episode"]!=i or set(data["config"]["train"]) & {101,202,303,*SEEDS}:
        raise ValueError(path)
    return data["config"]["reward"],local,digest(path)


def path_for(name,i,n,s):
    return OUT/f"{name}-{i}-{n}-{s}.json"


def run(job):
    name,i,n,s = job
    torch.set_num_threads(1)
    path = path_for(*job)
    net = policy(name,i)
    with TemporaryDirectory() as tmp, path.with_suffix(".log").open("a") as log, redirect_stdout(log):
        c,f = prepare_scenario(dict(read(ROOT/"config/pilot.json"),seed=s),demand_path(n),Path(tmp))
        ids = dict(name=n,seed=s,method=name,episode=i,**check_input(c,f,n,s))
        if path.exists():
            old = read(path)
            if old["model"]!=net[2] or any(old[k]!=v for k,v in ids.items()):
                raise ValueError(path)
        else:
            store(path,dict(**ids,**simulate(name,c,f,net)))
    return path.name


def results(name,i,cases=CASES):
    return [read(path_for(name,i,n,s)) for n,s in cases]


def ranking(name):
    return sorted((*rank(results(name,i)),i) for i in STEPS)


def study(name,workers):
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = [(name,i,n,s) for i in STEPS for n,s in CASES]
        for result in pool.map(run,jobs):
            print(result,flush=True)
        scores = ranking(name)
        write_csv(OUT/f"{name}-scores.csv",
                  [dict(episode=i,teleports=t,unfinished=u,P=p) for t,u,p,i in scores])
        for i in sorted({scores[0][-1],100}):
            for result in pool.map(run,[(name,i,n,s) for n,s in EXTRA]):
                print(result,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("algorithm",choices=TYPES)
    parser.add_argument("--workers",type=int,default=2)
    a = parser.parse_args()
    study(a.algorithm,a.workers)
