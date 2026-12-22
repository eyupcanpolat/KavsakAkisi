"""Kayıtlı ağları keşifsiz ve güncellemesiz çalıştır."""
import hashlib
import json
from contextlib import closing
from pathlib import Path

from metrics import save_summary
from rl.dqn import load, torch
from rl.env import Corridor


def evaluate(config, folder, model, gui=False, rate=None, device="cpu"):
    torch.set_num_threads(1)
    data, team = load(model, device)
    for agent in team.values():
        agent.online.eval()
    with closing(Corridor(data["config"]["reward"])) as env:
        obs, info = env.reset(config, folder, gui, rate)
        while True:
            actions = {j:a.choose(obs[j], info["masks"][j]) for j,a in team.items()}
            obs, _, terminated, truncated, info = env.step(actions)
            if terminated or truncated:
                break
        trace, arrived, departed, teleports = env.result
    save_summary(folder, config, arrived, departed, teleports)
    meta = dict(episode=data["episode"], model_sha256=hashlib.sha256(Path(model).read_bytes()).hexdigest(),
                changes=sum(r["changed"] for r in env.records), epsilon=0, device=device)
    (folder/"policy.json").write_text(json.dumps(meta, indent=2))
    return trace, arrived
