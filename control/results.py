"""Tamamlanmış koşuların kontrol günlüklerini birleştirir. Politika bu dosyayı kullanmaz."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from control.controller import stats
from report import table, fmt


def read(path):
    with path.open(encoding="utf8") as handle:
        return list(csv.DictReader(handle))


def summarize(target):
    runs = read(target/"runs.csv")
    lines = ["# Kapalı çevrim ölçümleri","",
             "Süreler milisaniye. Güvenli sınır beklemesi simülasyon saniyesi. "
             "Aynı anda çalışan deneylerin süreleri örtüşür. Hızlar koşu başına hesaplanır."]
    latencies, counts, rates = [], [], []
    active, by_junction = Counter(), Counter()
    failures = []
    for r in runs:
        if r["status"] != "ok":
            failures.append([r["scenario"],r["seed"],r["control"],r["error"]])
            continue
        if r["control"] != "threshold":
            continue
        folder = target/r["folder"]
        data = json.loads((folder/"control.json").read_text())
        producer = json.loads((folder/"producer.json").read_text())
        latencies.extend(read(folder/"latency.csv"))
        counts.append([r["scenario"],r["seed"],data["decisions"],data["requests"],data["changes"],
                       data["rejected"],data["timeouts"],data["fail_safe"]])
        rates.append([r["scenario"],r["seed"],fmt(data.get("run_elapsed_s")),fmt(producer["elapsed_s"]),fmt(producer["raw_per_s"]),
                      fmt(data["unique_per_s"]),fmt(data["windows_per_s"])])
        by_junction.update(data["by_junction"])
        for j,plans in data["active_s"].items():
            for name,t in plans.items():
                active[j,name] += t
    if failures:
        table(lines,"Başarısız koşular",["Senaryo","Tohum","Yöntem","Hata"],failures)
    if counts:
        counts.append(["Toplam","",*[sum(col) for col in list(zip(*counts))[2:]]])
    table(lines,"Kararlar",["Senaryo","Tohum","Karar","İstek","Değişim","Ret","Zaman aşımı","Güvenli duruş"],counts)
    lines.append("\nRet sayısı aynı topic üzerinden okunan diğer koşulara ait iletileri de içerir.")
    table(lines,"Gerçek çalışma süresi ve hız",["Senaryo","Tohum","Koşu (sn)","Akış süresi (sn)","Üretilen/sn",
          "Tekil işlenen/sn","Kavşak penceresi/sn"],rates)
    table(lines,"Plan süreleri",["Kavşak","Değişim","fixed (sn)","main (sn)","side (sn)"],
          ([j,n,active[j,"fixed"],active[j,"main"],active[j,"side"]] for j,n in sorted(by_junction.items())))
    for applied in (True,False):
        group = [r for r in latencies if (r["status"]=="applied")==applied]
        rows = []
        for k in (group[0] if group else {}):
            if not k.endswith(("_ms","_s")):
                continue
            values = [float(r[k]) for r in group if r[k]]
            if values:
                summary = stats(values)
                rows.append([k,summary["n"],sum(x<0 for x in values),
                            *[fmt(summary[f]) for f in ("mean","p50","p95","p99")]])
        table(lines,"Plan değişti" if applied else "Plan değişmedi",
              ["Ölçüm","n","Negatif","Ortalama","P50","P95","P99"],rows)
    lines.extend(["","İşleme ve iletim iki farklı sistem saatine dayanır. Negatif fark saat kaymasına "
                  "işaret eder. Ham farklar korunur. Bu durumda tek yönlü iletim güvenilir değildir. "
                  "total_ms ve verified_total_ms kaynak ile alıcıdaki aynı saati kullanır."])
    (target/"control_report.md").write_text("\n".join(lines)+"\n", encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target",type=Path)
    summarize(parser.parse_args().target)
