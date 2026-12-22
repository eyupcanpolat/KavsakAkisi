"""Doğrulama ve öğrenme kayıtlarından Türkçe karşılaştırma üret."""
import csv
from statistics import mean
from rl.team import curve
from rl.analysis import counts, table
from rl.env import AGENTS, PLANS
from rl.team_study import BASE, OUT, TYPES, EXTRA, ranking, results, read
from rl.validation import rank, write_csv


def training(name,folder):
    with (folder/"learning.csv").open() as f:
        rows = list(csv.DictReader(f))
    curve(folder,rows)
    seconds = read(folder/"runtime.json")["seconds"]
    return [name,seconds,seconds*300/int(rows[-1]["episode"]),rows[-1]["updates"],
            *(float(r["local_l2"]) for r in rows[-3:]),float(rows[-1]["central_l2"])]


def baseline():
    groups = {}
    with (BASE/"validation100/official.csv").open() as f:
        for r in csv.DictReader(f):
            method = r.pop("method")
            groups.setdefault(method,[]).append(dict(name=r.pop("name"),seed=int(r.pop("seed")),
                **{k:float(v) for k,v in r.items()}))
    return groups


def summary(name,rows):
    t,u,p = rank(rows)
    return [name,t,u,p,*(mean(r[k] for r in rows) for k in
                         ("wait","main","side","p95","queue","throughput","co2","observed"))]


def behavior(label,rows):
    for j in AGENTS:
        decisions = [d for r in rows for d in r["decisions"] if d["junction"]==j]
        invalid = sum(not d["mask"][PLANS.index(d["selected"])] or
                      d["selected"]!=d["actual"] or not d["verified"] for d in decisions)
        yield [label,j,counts(decisions),sum(d["changed"] for d in decisions),invalid,
               "evet" if len({d["actual"] for d in decisions})==1 else "hayır",
               counts([d for d in decisions if d["selected_s"]<=540]),
               counts([d for d in decisions if d["selected_s"]>540])]


def report():
    lines = ["# CPU pilotları", "Süre saniyedir. 300 bölüm tahmini doğrusal ve doğrulama hariçtir. Δ değerleri başlangıca göre L2 uzaklığıdır."]
    table(lines,["Ağ","100 bölüm","300 tahmin","Adım","Δ K1","Δ K2","Δ K3","Δ merkez"],
          [training(name,BASE/f"{name}100") for name in TYPES])
    groups = baseline()
    actions,extra,official = [],[],[]
    for name in TYPES:
        scores = ranking(name)
        table(lines,[name+" teleport","Eksik","P","Bölüm"],scores)
        for role,i in (("seçilen",scores[0][-1]),("son",100)):
            label = f"{name} {i} {role}"
            rows = groups[label] = results(name,i)
            actions.extend(behavior(label,rows))
            official.extend(dict(label=label,**{k:v for k,v in r.items() if k!="decisions"}) for r in rows)
            for profile in ("switch","burst"):
                diagnostic = [r for r in results(name,i,EXTRA) if r["name"]==profile]
                extra.extend(behavior(label+" "+profile,diagnostic))
    write_csv(OUT/"official.csv",official)
    lines += ["## S1–S3, 511 ve 512", "Teleport ve eksik toplamdır. Diğer sütunlar altı koşunun ortalamasıdır. Gözlenen bekleme yola çıkanları kapsar ve tamamlanmayanlarda alt sınırdır. ep10 ve ep100 MADQN 100 eğitimine aittir."]
    table(lines,["Yöntem","Teleport","Eksik","P","Bekleme sn","Ana sn","Yan sn","P95 sn","Kuyruk","Araç/sa","CO₂ kg","Gözlenen sn"],
          [summary(k,v) for k,v in groups.items()])
    headers = ["Model","Ajan","Dengeli/ana/yan","Değişim","Geçersiz","Tek plan","İlk 6","Son 6"]
    table(lines,headers,actions)
    lines += ["## Ek profiller", "İlk ve son altı kararın dağılımı tek başına nedensel tepkiyi kanıtlamaz."]
    table(lines,headers,extra)
    (OUT/"report.md").write_text("\n".join(lines),encoding="utf8")


if __name__=="__main__":
    report()
