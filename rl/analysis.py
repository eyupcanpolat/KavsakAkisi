"""Gerçek doğrulama çıktılarının eşleştirilmiş raporu ve replay teşhisi."""
import csv
import json
from pathlib import Path
from statistics import mean, pstdev
import argparse

from rl.study import (OFFICIAL, DIAGNOSTICS, METHODS, BASE, SEEDS, AGENTS, PLANS,
                      load, torch, digest)
from rl.env import reward

COLUMNS = ("mean_waiting_s","mean_queue_vehicles","co2_total_kg","active_veh_h",
           "side_wait","main_wait","unfinished","teleports")
LABELS = ("Bekleme sn","Kuyruk","CO₂ kg","Araç/sa","Yan sn","Ana sn","Eksik","Teleport")


def write_csv(path, rows):
    with path.open("w",newline="",encoding="utf8") as f:
        w = csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def table(lines, headings, records):
    lines += ["","| "+" | ".join(headings)+" |","|"+"---|"*len(headings)]
    for row in records:
        lines.append("| "+" | ".join(f"{v:.3f}" if isinstance(v,float) else str(v) for v in row)+" |")
    lines.append("")


def counts(rows):
    return "/".join(str(sum(r["actual"]==p for r in rows)) for p in PLANS)


def audit(run):
    rows = run["decisions"]
    if run["method"] == "fixed":
        if rows:
            raise ValueError("Fixed-Time için karar kaydı")
        return
    for j in AGENTS:
        active = "fixed"
        path = [r for r in rows if r["junction"]==j]
        if len(path)!=12:
            raise ValueError("Eksik çevrim")
        for i,r in enumerate(path,1):
            plan = r["actual"]
            if not (r["previous"]==active and r["phase"]==0 and r["selected_s"]==90*i
                    and r["checked_s"]==90*i+1 and r["end_s"]==90*(i+1)
                    and r["applied_s"]==(90*i+1 if plan!=active else None)
                    and r["verified"] and r["selected"]==plan and all(r["mask"])
                    and (r["q"] is None or r["q"].index(max(r["q"]))==PLANS.index(plan))):
                raise ValueError((j,r))
            active = plan


def replay_report(model):
    data,team = load(BASE/model/"last.pt")
    result = []
    for j,a in team.items():
        x,b,r,_,mask,terminal = zip(*a.buffer)
        with torch.no_grad():
            q = a.online(a.tensor(x))
        result.append(dict(model=model,agent=j,unique=len(set(x)),samples=len(x),
                           terminal=sum(terminal),mask_errors=sum(any(m) if t else not all(m)
                                                                   for m,t in zip(mask,terminal)),
                           side_zero=mean(row[2]==0 for row in x),
                           counts=[b.count(i) for i in range(3)],
                           greedy=torch.bincount(q.argmax(1),minlength=3).tolist(),
                           q_mean=q.mean(0).tolist(),q_min=q.amin(0).tolist(),q_max=q.amax(0).tolist(),
                           features=[dict(sd=pstdev(v),minimum=min(v),maximum=max(v),
                                          saturated=mean(abs(z)>=1 for z in v)) for v in zip(*x)]))
    return result


def report(out):
    torch.set_num_threads(1)
    cases = OFFICIAL+DIAGNOSTICS
    models = {m:digest(BASE/m/"last.pt") for m in METHODS if m.startswith("pilot")}
    rs, decisions, results = {}, [], []
    for n in cases:
        for seed in SEEDS:
            inputs = set()
            for m in METHODS:
                run = json.loads((out/f"{n}-{seed}-{m}.json").read_text())
                if (run["name"],run["seed"],run["method"],run["model"]) != (n,seed,m,models.get(m)):
                    raise ValueError("Yanlış koşu veya model")
                inputs.add((run["network"],run["routes"],run["config"]))
                audit(run)
                record = {**run["summary"],"side_wait":run["side_wait"],"main_wait":run["main_wait"]}
                rs[n,seed,m] = (record,run["decisions"],run["trace"])
                results.append(dict(case=n,seed=seed,method=m,**record))
                for row in run["decisions"]:
                    decisions.append(dict(case=n,seed=seed,method=m,**row))
            if len(inputs)!=1:
                raise ValueError("Eşleşmeyen girdiler")
    write_csv(out/"decisions.csv",decisions)
    write_csv(out/"results.csv",results)
    replay = [r for m in models for r in replay_report(m)]
    (out/"replay.json").write_text(json.dumps(replay,indent=2))
    lines = ["# Keşifsiz doğrulama · 511 ve 512", "",
             "Her değer iki tohumun eşit ağırlıklı ortalamasıdır. Bekleme tamamlanan yolculuklar içindir. "
             "Yan ve ana sütunları kalkış rotasına göre tüm yolculuktaki beklemeyi verir. "
             "Akış ilk 900 saniyedeki varışların saatlik karşılığıdır. Kuyruk kavşak başına duran araç sayısıdır.",
             "", "fixed mevcut Fixed-Time, balanced dengeli, main ana, side yan planı sürekli seçen yardımcı politikadır. "
             "Pilotlar ve yardımcılar 90 sn dengeli başladı. Her seçim üç kavşakta ayrı doğrulandı. "
             "Dağılımlar dengeli / ana / yan sırasındadır. Δ doğrulanan gerçek plan değişimi sayısıdır."]
    for n in cases:
        if n in ("S1","main"):
            lines.append("## "+("Mevcut senaryolar" if n=="S1" else "Yalnız teşhis profilleri"))
        lines.append("### "+n)
        perf, act = [], []
        for m in METHODS:
            runs = [rs[n,s,m] for s in SEEDS]
            perf.append([m]+[mean(x[0][k] for x in runs) for k in COLUMNS])
            if m in models:
                rows = [r for _,a,_ in runs for r in a]
                act.append([m]+[counts([r for r in rows if r["junction"]==j]) for j in AGENTS]+
                           [sum(r["changed"] for r in rows)])
        table(lines,["Politika",*LABELS],perf)
        table(lines,["Ağ",*AGENTS,"Δ"],act)
    lines += ["## Kontrol ölçümleri",
              "Aynı tohumda 3600 satırlık junctions.csv dosyasının SHA-256 özeti karşılaştırıldı."]
    for group,ns in [("Mevcut",OFFICIAL),("Teşhis",DIAGNOSTICS)]:
        for x,y in [("fixed","balanced"),("main","pilot12"),("main","pilot50")]:
            k = sum(rs[n,s,x][2]==rs[n,s,y][2] for n in ns for s in SEEDS)
            lines += [f"- {group} · {x} ve {y} birebir aynı {k}/{len(ns)*2}"]
    lines += ["","## Aynı yörüngelerde iki ödül hesabı",
              "Kavşak ve tam çevrim başına ortalama. Daha yüksek değer daha iyi. "
              "İki formülün ölçekleri farklıdır. Yalnız aynı sütun içindeki sıralamayı karşılaştırın."]
    weights = [json.loads((BASE/m/"config.json").read_text())["reward"] for m in models]
    table(lines,["Profil","Politika","İlk ödül","Yeni ödül"],
          ([n,m,*[mean(reward(r,w) for s in SEEDS for r in rs[n,s,m][1]) for w in weights]]
           for n in cases for m in ("balanced","main","side")))
    lines += ["## Aynı başlangıç planında ağ yanıtı",
              "511 tohumu, ilk 90 sn. Giriş ve duruşlar önceki gerçek çevrimden gelir. "
              "Ana ve yan girişler normalize değerlerden geri hesaplanmıştır. Her yönde 20 üst sınırı vardır."]
    table(lines,["Kavşak","Profil","Ana giriş","Yan giriş","Q D","Q A","Q Y","Plan"],
          ([j,n,round(20*sum(r["obs"][3:5])),round(20*r["obs"][5]),*r["q"],r["actual"]]
           for j in AGENTS for n in DIAGNOSTICS for r in rs[n,511,"pilot50"][1][:3] if r["junction"]==j))
    lines += ["## Talep yönünün değiştiği koşu · 511",
              "Talep 450. saniyede değişir. İlk yeni çevrim 540. saniyede gözlenir. "
              "Sonuçlar ağın gerçek ziyaret ettiği durumlar içindir."]
    table(lines,["Kavşak","Sn","Önceki","Ana kuyruk","Yan kuyruk","Q D","Q A","Q Y","Plan"],
          ([r["junction"],r["selected_s"],r["previous"],10*sum(r["obs"][:2]),10*r["obs"][2],
            *r["q"],r["actual"]] for r in rs["switch",511,"pilot50"][1]))
    (out/"report.md").write_text("\n".join(lines)+"\n",encoding="utf8")


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=BASE/"study")
    report(p.parse_args().out)
