"""Gerçek replay verisi üzerinde tek ajan seçimi ve güncelleme süresi."""
import argparse
from pathlib import Path
from time import perf_counter
from rl.dqn import load, torch


def benchmark(path, device, n=200):
    _, team = load(path, device)
    agent = team["K1"]
    if len(agent.buffer) < agent.cfg["batch"]:
        raise ValueError("Yeterli gerçek deneyim yok")
    obs = agent.buffer[0][0]
    mask = (True,True,True)
    for name, op in [("action",lambda: agent.choose(obs,mask)),("update",agent.update)]:
        for _ in range(20):
            op()
        if device == "cuda":
            torch.cuda.synchronize()
        start = perf_counter()
        for _ in range(n):
            op()
        if device == "cuda":
            torch.cuda.synchronize()
        print(device,name,round(1000*(perf_counter()-start)/n,4),"ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    print(torch.__version__, torch.version.cuda, torch.cuda.is_available())
    benchmark(args.model,"cpu")
    if torch.cuda.is_available():
        print(torch.cuda.get_device_name())
        benchmark(args.model,"cuda")
