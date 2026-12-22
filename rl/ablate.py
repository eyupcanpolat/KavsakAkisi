"""Önceden tanımlı tek değişkenli kısa eğitimler."""
import json
from concurrent.futures import ProcessPoolExecutor
from pilot import ROOT
from rl.train import train

OUT = ROOT/"outputs/rl/ablation"
ARMS = {"reference":{}, "short":{"window":10}, "narrow":{},
        "volume":{"volume_share":.75}, "scale":{"smooth_reverse":True},
        "exit":{"separate_exit":True}, "original":{}}


def settings(arm):
    cfg = json.loads((ROOT/"config/madqn50.json").read_text())
    cfg.update(fast=True, explore_episodes=18)
    cfg["reward"].update(ARMS[arm])
    if arm=="original":
        cfg["reward"] = dict(json.loads((ROOT/"config/madqn.json").read_text())["reward"],
                             cycle_observation=True)
    if arm=="narrow":
        cfg["scenarios"] = ["S1","S2","S3"]*3
    return cfg


def run(arm):
    out = OUT/arm
    out.mkdir(parents=True,exist_ok=True)
    path = out/"arm.json"
    if (out/"last.pt").exists():
        raise FileExistsError(out)
    path.write_text(json.dumps(settings(arm),indent=2))
    train(18,"cpu",config=path,output=out)
    return arm


if __name__=="__main__":
    with ProcessPoolExecutor(max_workers=3) as pool:
        for name in pool.map(run,ARMS):
            print(name,"OK",flush=True)
