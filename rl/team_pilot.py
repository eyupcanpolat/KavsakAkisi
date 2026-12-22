"""Her iki çalışma kontrolünden sonra bağımsız CPU pilotlarını çalıştır."""
import csv
from rl.team import TYPES, config, train
from rl.team_study import BASE, read, study


def checked_run(name, episodes, out):
    if not (out/"runtime.json").exists():
        train(name,"cpu",out,episodes)
    if read(out/"config.json")!=config(name) or read(out/"runtime.json")["end"]!=episodes:
        raise ValueError(f"Önceki koşu uyumsuz {out}")
    with (out/"learning.csv").open() as f:
        rows = list(csv.DictReader(f))
    if len(rows)!=3*episodes or any(r["device"]!="cpu" or int(r["updates"])<=0 or
        not float(r["local_l2"])>0 or not float(r["central_l2"])>0 for r in rows[-3:]):
        raise RuntimeError(f"Ağırlık değişimi doğrulanamadı {out}")
    print(out,rows[-1]["updates"],[r["local_l2"] for r in rows[-3:]],rows[-1]["central_l2"],flush=True)


if __name__=="__main__":
    for name in TYPES:
        checked_run(name,5,BASE/f"{name}_check")
    for name in TYPES:
        checked_run(name,100,BASE/f"{name}100")
    for name in TYPES:
        study(name,2)
    from rl.team_report import report
    report()
