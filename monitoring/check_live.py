"""Çalışan yerel yığındaki S2 eşik koşusunu Grafana üzerinden izle."""
import json
import subprocess
import sys
import time
from urllib.request import Request, urlopen

from monitoring.verify import ROOT, check

BASE = "http://127.0.0.1:3301"
OUT = ROOT / "outputs/grafana"


def target(name):
    with urlopen(BASE + "/api/dashboards/uid/ka-" + name, timeout=15) as r:
        return json.load(r)["dashboard"]["panels"][0]["targets"][0]


def snapshot(q, run="latest"):
    sql = q["rawSql"].replace("${run:sqlstring}", "'" + run.replace("'", "''") + "'")
    body = {"queries": [dict(q, rawSql=sql)], "from": "now-24h", "to": "now"}
    req = Request(BASE + "/api/ds/query", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urlopen(req, timeout=30) as r:
        frame, = json.load(r)["results"]["A"]["frames"]
    names = [f["name"] for f in frame["schema"]["fields"]]
    rows = [dict(zip(names, values)) for values in zip(*frame["data"]["values"])]
    summary, = [r for r in rows if r["scope"] == "summary"]
    check(all(r["selected_id"] == summary["selected_id"] for r in rows), "Karışık koşu")
    if "Kabul" in summary:
        check(sum(r["Kabul"] for r in rows if r["scope"] == "curve") == summary["Kabul"], "Gecikme")
        if summary["span_ms"] >= 1000:
            check(abs(float(summary["Hız"]) - summary["processed"]*1000/summary["span_ms"]) <= .051, "Hız")
        else:
            check(summary["Hız"] in ("Spark bekleniyor", "Ölçüm sürüyor"), "Erken hız")
    return summary


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    system, live = target("system"), target("live")
    old = snapshot(system)["selected_id"]
    current = None
    phases = set()
    with (OUT/"s2.log").open("w") as log, (OUT/"s2.jsonl").open("w", encoding="utf8") as evidence:
        with subprocess.Popen([sys.executable, "-u", "pilot.py", "--scenario", "S2", "--seed", "406",
                               "--control", "threshold", "--speed", "8"], cwd=ROOT,
                              stdout=log, stderr=subprocess.STDOUT) as pilot:
            deadline = time.monotonic() + 600
            while time.monotonic() < deadline:
                s = snapshot(system)
                if s["selected_id"] != old:
                    current = current or s["selected_id"]
                    l = snapshot(live)
                    check(current == s["selected_id"] == l["selected_id"], "Koşu değişti")
                    check(s["Deney"] == l["Deney"] == "S2 · Eşik · 406", "Yanlış deney")
                    print(json.dumps([s,l], ensure_ascii=False), file=evidence, flush=True)
                    phase = "start" if s["span_ms"] < 1000 else "running"
                    if s["Durum"] == l["Durum"] == "Tamamlandı":
                        phase = "end"
                    if phase not in phases:
                        print(phase, current, s["Simülasyon"], s["Ham"], s["Pencere"], s["Karar"],
                              s["Kabul"], ascii(s["Hız"]), flush=True)
                        phases.add(phase)
                    if phase == "end" and s["Kabul"] == 360:
                        check(s["Pencere"] == s["Karar"] == l["Karar"] == 360, "Eksik karar")
                        check(s["Ham"] == l["Ham"] == 3600 and s["Simülasyon"] == l["Simülasyon"] == 1200, "Ham")
                        check(s["Aşım"] == s["Geçersiz"] == 0, "Kontrol")
                        break
                check(pilot.poll() in (None, 0), "SUMO için s2.log dosyasına bakın")
                time.sleep(3 if "running" in phases else .25)
            check(pilot.wait(timeout=60) == 0 and phases == {"start", "running", "end"}, phases)
            if old:
                check(snapshot(system, old)["selected_id"] == old, "Sabit koşu")
            check(snapshot(live)["selected_id"] == current, "Son koşu")


if __name__ == "__main__":
    main()
