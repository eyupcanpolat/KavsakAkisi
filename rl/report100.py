"""Tekrarlanabilir eğitim denetimi ve eşleşmiş doğrulama tabloları."""
import csv
from statistics import mean, pstdev

from rl.ablate import ARMS
from rl.analysis import table, write_csv, counts
from rl.env import components
from rl.validation import (read, BASE, OUT, CHECKS, AGENTS, PLANS, METHODS, OFFICIAL, CASES,
                           DIAGNOSTICS, EXTRA, results, archived, rank, ranking, load, torch,
                           model_path, digest, audit)

TERMS = ("queue_cost","delay_cost","main_cost","side_cost","tail_cost","flow_gain","change_cost")
SCORES = ("wait","main","side","p95","queue","throughput","co2","unfinished","teleports")
HEAD = ["Genel sn","Ana sn","Yan sn","P95 sn","Kuyruk","Araç/sa","CO₂ kg","Eksik","Teleport"]
NAMES = ["ileri kuyruk","ters kuyruk","yan kuyruk","ileri giriş","ters giriş","yan giriş",
         "ileri tepe","ters tepe","yan tepe","yan duruş","dengeli","ana","yan","plan yaşı","ana duruş"]
SNAP = NAMES[:3]+["ana araç","yan araç","bekleme","hız","doluluk","faz","faz yaşı"]+NAMES[10:14]+["araç farkı"]


def stats(model):
    data,team = load(BASE/model/"last.pt")
    rows = []
    for j,agent in team.items():
        x,a,r,y,mask,d = zip(*agent.buffer)
        if len(x)!=data["episode"]*12 or sum(d)!=data["episode"] or any(
            tuple(m)!=(not terminal,)*3 for m,terminal in zip(mask,d)):
            raise ValueError("Replay sayıları veya maskeler uyuşmadı")
        for i,values in enumerate(zip(*x)):
            rows.append(dict(model=model,agent=j,idx=i,feature=(SNAP if model=="pilot12" else NAMES)[i],
                             n=len(x),minimum=min(values),maximum=max(values),avg=mean(values),
                             sd=pstdev(values),zero=values.count(0.)/len(values),
                             ceiling=sum(abs(v)==1 for v in values)/len(values)))
    return rows


def terms_for(method,agent):
    weights = read(BASE/("pilot100" if method in CHECKS else method)/"config.json")["reward"]
    records = [x for n,s in CASES for x in entries(n,s,method) if x["junction"]==agent]
    terms = [components(x,weights) for x in records]
    if any(abs(sum(t.values())-r["reward"])>1e-7 for t,r in zip(terms,records)):
        raise ValueError("Ödül bileşenleri tutarsız")
    return [mean(t[k] for t in terms) for k in TERMS]+[mean(r["reward"] for r in records)]


def entries(n,s,method):
    if method in METHODS:
        return archived(n,s,method)["decisions"]
    return read(OUT/f"{n}-{s}-{method}.json")["decisions"]


def collect(methods):
    rows = []
    for n,s in CASES:
        old = read(OUT/f"{n}-{s}-legacy.json")
        for m in methods:
            r = old["results"][m] if m in METHODS else read(OUT/f"{n}-{s}-{m}.json")
            rows.append(dict(name=n,seed=s,method=m,**{k:r[k] for k in
                        (*SCORES,"observed","observed_total","not_departed")}))
    return rows


def training(lines):
    folder = BASE/"pilot100"
    hist = list(csv.DictReader((folder/"learning.csv").open()))
    runtime = read(folder/"runtime.json")
    if len(hist)!=300 or runtime["end"]!=100:
        raise ValueError("Eksik eğitim")
    lines.extend(["## CPU eğitimi", "",
                  f"100 bölüm toplam {runtime['seconds']:.2f} sn, ortalama {runtime['seconds']/100:.2f} sn. "
                  "Süre ilk bölümden son kayda kadar duvar saatidir. Eşzamanlı doğrulama ve testler yük oluşturdu."])
    rows,agent_parts = [],[]
    for j in AGENTS:
        a = [r for r in hist if r["agent"]==j]
        prev = 0
        losses = []
        for r in a:
            u = int(r["updates"])
            if u>prev:
                losses.append((u-prev)*float(r["loss"]))
            prev = u
        rows.append([j,u,float(a[-1]["delta_l2"]),mean(float(r["reward"]) for r in a),
                     sum(losses)/u,*[sum(int(r[k]) for r in a) for k in PLANS]])
        agent_parts.append([j,*[mean(float(r[k]) for r in a) for k in TERMS]])
    table(lines,["Ajan","Güncelleme","L2 fark","Ödül","Huber","D","A","Y"],rows)
    table(lines,["Ajan","Kuyruk","Duruş oranı","Ana","Yan","Uzun yan","Akış","Değişim"],agent_parts)
    curve(hist)


def curve(hist):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="660" viewBox="0 0 1000 660">',
             '<rect width="100%" height="100%" fill="#fafafa"/>',
             '<g font-family="Segoe UI, sans-serif" fill="#162845" font-size="15">']
    for i,(key,label) in enumerate([("reward","Yerel ödül"),("loss","Huber kaybı"),("epsilon","Epsilon")]):
        y = 50+i*210
        series = {j:[float(r[key]) if r[key] else None for r in hist if r["agent"]==j] for j in AGENTS}
        lo = min(v for a in series.values() for v in a if v is not None)
        hi = max(v for a in series.values() for v in a if v is not None)
        parts.append(f'<text x="80" y="{y-22}" font-weight="bold">{label} · bölüm bazında</text>')
        for p in range(3):
            yy = y+p*70
            parts.append(f'<path d="M80 {yy}H965" stroke="#ccd8e1"/><text x="8" y="{yy+5}">{hi-(hi-lo)*p/2:.2f}</text>')
        for ep in (1,20,40,60,80,100):
            parts.append(f'<text x="{80+8.9*(ep-1)}" y="{y+160}">{ep}</text>')
        for k,(j,color) in enumerate(zip(AGENTS,("#036c86","#ae5133","#6b51bb"))):
            if key=="epsilon" and k:
                continue
            points=" ".join(f"{80+x*8.9},{y+140*(hi-v)/max(1e-8,hi-lo)}"
                            for x,v in enumerate(series[j]) if v is not None)
            name = "Ortak" if key=="epsilon" else j
            parts.append(f'<text x="{750+70*k}" y="{y-22}" fill="{color}">{name}</text>')
            parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="1.7"/>')
    (OUT/"curves.svg").write_text("".join(parts)+"</g></svg>",encoding="utf8")


def report():
    torch.set_num_threads(1)
    selection = ranking(CHECKS)
    best = selection[0]["method"]
    methods = list(dict.fromkeys([*METHODS,"ep100",best]))
    rows = collect(methods)
    write_csv(OUT/"official.csv",rows)
    lines = ["# MADQN 100 · ölçüm raporu","",f"Önceden belirlenen ölçüte göre seçilen kayıt **{best}**. "
             "ep100 son bölümdür. Seçim verisi 511 ve 512 tohumlarını içerir. Nihai test sonucu değildir.",
             "", "## Tek değişkenli eğitim deneyleri","",
             "Her kol 18 bölüm ve ajan başına 201 güncelleme aldı. Düşük seçim puanı tercih edilir. "
             "Aşağıdaki sütunlar altı koşunun ortalamasıdır. Eksik araç ve teleport sayıları toplamdır."]
    cols = ["method","cost",*SCORES]
    for title,items in [("",ranking(ARMS)),("## Checkpoint sıralaması",selection)]:
        if title:
            lines.append(title)
        table(lines,["Kol","Puan",*HEAD],([r[k] for k in cols] for r in items))
    lines += ["## S1–S3 eşleşmiş koşular","",
              "İki tohum eşit ağırlıktadır. Ana ve yan sınıfları kalkış rotasıyla tanımlanır. "
              "Bekleme ve P95 varan araçların tüm yolculuğu içindir. İki koşunun P95 değerleri ortalanır. "
              "Akış ve kavşak başına duran araç sayısı ilk 900 sn, CO₂ tüm simülasyon içindir."]
    lines += ["Ortalama puan seçim kuralındaki 0,60 genel, 0,25 yan ve 0,15 P95 ağırlıklarını kullanır."]
    table(lines,["Politika","Puan",*HEAD],
          ([m,mean(.60*r["wait"]+.25*r["side"]+.15*r["p95"] for r in rows if r["method"]==m),
            *[mean(r[k] for r in rows if r["method"]==m) for k in SCORES]] for m in methods))
    for n in OFFICIAL:
        lines += ["### "+n]
        table(lines,["Politika",*HEAD],([m,*[mean(r[k] for r in rows if r["method"]==m and r["name"]==n)
              for k in SCORES]] for m in methods))
    lines += ["## Keşifsiz seçimler","",
              "Her hücrede dengeli / ana / yan geri okuma adedi bulunur. Son sütun tüm gerçek değişimlerdir."]
    actions = []
    for names,title in [(OFFICIAL,"Mevcut"),(DIAGNOSTICS,"Ek")]:
        for n in [*names,title]:
            for m in methods[4:]:
                a = [r for case in (names if n==title else [n]) for s in (511,512) for r in entries(case,s,m)]
                actions.append([n,m,*[counts([r for r in a if r["junction"]==j]) for j in AGENTS],
                                sum(r["changed"] for r in a)])
    table(lines,["Profil","Model",*AGENTS,"Değişim"],actions)
    lines += ["## Ek profillerde tamamlanma","",
              "Eksik ve giremeyen araç sayısı iki koşunun toplamıdır. Gözlenen sütunu giren tüm araçların "
              "simülasyon bitimine kadarki ortalama beklemesidir. Kalan bekleme bilinmez. Eksik sayılarını önce okuyun."]
    extra = []
    for m in methods[6:]:
        for r in results(m,EXTRA):
            audit(r)
            if digest(model_path(m))!=r["model"]:
                raise ValueError("Model uyuşmadı")
            extra.append({k:v for k,v in r.items() if k!="decisions"})
    write_csv(OUT/"extra.csv",extra)
    table(lines,["Profil","Model","Eksik","Giremedi","Varan sn","Gözlenen sn","Yan sn","Akış"],
          ([n,m,*[sum(r[k] for r in extra if r["method"]==m and r["name"]==n) for k in ("unfinished","not_departed")],
            *[mean(r[k] for r in extra if r["method"]==m and r["name"]==n)
              for k in ("wait","observed","side","throughput")]] for n in DIAGNOSTICS for m in methods[6:]))
    lines += ["## Yerel ödül bileşenleri","",
              "S1–S3 doğrulamasında her kavşak için 72 tam çevrimin ortalaması. Sütunlar işaretli katkılardır. "
              "İlk modelin formülü farklıdır. Ödül büyüklüğü modeller arası başarı ölçütü değildir."]
    table(lines,["Model","Ajan","Kuyruk","Duruş oranı","Ana","Yan","Uzun yan","Akış","Değişim","Ödül"],
          ([m,j,*terms_for(m,j)] for m in methods[4:] for j in AGENTS))
    training(lines)
    obs = [r for m in ("pilot12","pilot50","pilot100") for r in stats(m)]
    write_csv(OUT/"observations.csv",obs)
    lines += ["## Eğitim gözlemleri","",
              "Güncel ağın ziyaret ettiği durumlar yerine her eğitimin saklanmış tüm geçiş başlangıçları kullanıldı. "
              "SS popülasyon standart sapmasıdır. Sıfır ve sınır sütunları oran verir. İkili planlarda sınır doğaldır."]
    for m in ("pilot12","pilot50","pilot100"):
        lines.append("### "+m)
        table(lines,["Ajan","İndeks","Özellik","Min","Maks","Ort.","SS","Sıfır","Mutlak sınır"],
              ([r[k] for k in ("agent","idx","feature","minimum","maximum","avg","sd","zero","ceiling")]
               for r in obs if r["model"]==m))
    (OUT/"report.md").write_text("\n".join(lines)+"\n",encoding="utf8")


if __name__=="__main__":
    report()
