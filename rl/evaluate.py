"""Kayıtlı ağları keşifsiz ve güncellemesiz çalıştır."""
import hashlib
import json
from contextlib import closing
from pathlib import Path

from metrics import save_summary
from rl.dqn import load, torch
from rl.env import Corridor


def evaluate(config, folder, model, gui=False, rate=None, device="cpu", algorithm="madqn", *, viewer=None):
    torch.set_num_threads(1)
    if algorithm == "madqn":
        data, team = load(model, device, inference=True)
        for agent in team.values():
            agent.online.eval()
        def decide(j,x,m):
            return team[j].choose(x,m)
    else:
        from rl.team import load as load_team
        data, local = load_team(model,algorithm,device)
        def decide(j,x,m):
            return local.decide(j,x,m)[0]
    with closing(Corridor(data["config"]["reward"])) as env:
        obs, info = env.reset(config, folder, gui, rate, viewer=viewer)
        while True:
            actions = {j:decide(j,obs[j],info["masks"][j]) for j in env.agents}
            obs, _, terminated, truncated, info = env.step(actions)
            if terminated or truncated:
                break
        trace, arrived, departed, teleports = env.result
    save_summary(folder, config, arrived, departed, teleports)
    if algorithm!="madqn":
        (folder/"madqn.csv").rename(folder/(algorithm+".csv"))
    meta = dict(algorithm=algorithm,episode=data["episode"], model_sha256=hashlib.sha256(Path(model).read_bytes()).hexdigest(),
                changes=sum(r["changed"] for r in env.records), epsilon=0, device=device)
    (folder/"policy.json").write_text(json.dumps(meta, indent=2))
    return trace, arrived
