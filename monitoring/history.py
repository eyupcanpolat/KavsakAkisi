"""Yalnız tamamlanmış, tutarlı deneyleri içe aktar. Deney dosyaları salt okunur."""
import csv
import hashlib
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from monitoring.model import feedback, insert, record, require, decision
from streaming.schemas import CONFIG


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return sha(json.dumps(value,sort_keys=True).encode())


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def read(path):
    with path.open(encoding="utf8") as file:
        return list(csv.DictReader(file))


def reports(folder, identity, seconds):
    meta = load(folder/"control.json")
    require(meta["success"] and not meta["timeouts"])
    rows = read(folder/"decisions.csv")
    actions = {a["decision_id"]:a for a in read(folder/"control_actions.csv")}
    actual = {(r["junction"],int(r["time_s"])):r for r in read(folder/"junctions.csv")}
    expected = {(j,t) for j in CONFIG["approaches"] for t in range(0,seconds,CONFIG["window_seconds"])}
    require(len(rows)==len(expected)==meta["decisions"])
    applied = set()
    for original in rows:
        d = dict(original)
        for k in ("schema_version","seed","source_window_start_s","source_window_end_s","consecutive","phase","applied_s"):
            if d.get(k):
                d[k] = int(d[k])
        for k in ("levels","approaches","scores"):
            d[k] = json.loads(d[k])
        if d.get("monotonic_ms"):
            d["monotonic_ms"] = float(d["monotonic_ms"])
        require(all(d[k]==v for k,v in identity.items()))
        j = d["junction_id"]
        expected.remove((j,d["source_window_start_s"]))
        require(d["source_window_end_s"]==min(seconds,d["source_window_start_s"]+CONFIG["window_seconds"]))
        d["verified"] = d["verified"]=="True"
        if d["status"]=="applied":
            t = d["applied_s"]
            require(t<seconds and actions[d["decision_id"]]==original)
            require(actual[j,t]["plan"]==d["actual_plan"] and actual[j,t]["phase"]=="0")
            require(actual[j,t-1]["plan"]==d["current_plan"])
            applied.add((j,t))
        yield decision(d)
        yield from feedback(d)
    require(len(applied)==meta["changes"] and applied=={
        (j,t) for j,t in actual if t>1 and actual[j,t]["plan"]!=actual[j,t-1]["plan"]})


def archive(root, manifest, entry, line):
    folder = (root/entry["folder"]).resolve()
    require(root.resolve() in folder.parents and entry["status"]==line["status"]=="ok")
    config = load(folder/"config.json")
    summary = load(folder/"summary.json")
    require(all(str(summary[k] if summary[k] is not None else "")==line[k] for k in summary))
    require(summary["planned"]==summary["arrived"]+summary["unfinished"]==config["planned"])
    require(entry["scenario"]==line["scenario"] and entry["seed"]==int(line["seed"])==config["seed"]
            and entry["control"]==line["control"] and line["folder"]==entry["folder"])
    net = entry.get("network_sha256",manifest.get("network_sha256"))
    require(net and len(net)==64 and config["routes"]=="routes.rou.xml")
    for key,name in (("config","config.json"),("routes","routes.rou.xml")):
        require(sha((folder/name).read_bytes())==entry[key+"_sha256"]==line[key+"_sha256"])
    for key,value in (("demand",config["demand"]),("incident",config["demand"].get("incident"))):
        if key+"_sha256" in entry:
            require(digest(value)==entry[key+"_sha256"]==line[key+"_sha256"])
    if "network_sha256" in entry:
        require(net==line["network_sha256"])
    conditions = digest([net,entry["config_sha256"],entry["routes_sha256"],manifest.get("step_s",1)])
    identity = dict(schema_version=1,scenario=entry["scenario"],seed=config["seed"],control_method=entry["control"])
    if (folder/"producer.json").exists():
        producer = load(folder/"producer.json")
        require(producer["success"] and producer["raw"]==config["seconds"]*len(config["signals"])
                and producer["produced"]==producer["acknowledged"] and all(producer[k]==v for k,v in identity.items()))
        identity["run_id"] = producer["run_id"]
    else:
        require(entry["control"] in ("fixed","madqn","qmix","mappo"))
        if entry["control"] in ("madqn","qmix","mappo"):
            require(load(folder/"policy.json").get("algorithm","madqn")==entry["control"])
            require(load(folder/"policy.json")["model_sha256"]==entry["model_sha256"]==line["model_sha256"])
        identity["run_id"] = "archive-"+digest([root.name,entry["folder"]])[:32]
    rows = list(reports(folder,identity,config["seconds"])) if entry["control"]=="threshold" else []
    timings = [r["total_ms"] for r in rows if r["kind"]=="receipt"]
    # Arşivde olay saati olmayan özet için dosya değiştirme zamanı.
    stamp = datetime.fromtimestamp((folder/"summary.json").stat().st_mtime,timezone.utc).isoformat()
    result = dict(identity,**summary,conditions=conditions,experiment=root.name,network_sha256=net,
                  config_sha256=entry["config_sha256"],routes_sha256=entry["routes_sha256"])
    if manifest.get("phase") == "final":
        require(entry["phase"] == "final" and line["phase"] == "final")
        result.update(phase="final", changes=entry["changes"])
        if entry["control"] in ("madqn","qmix","mappo"):
            for key in ("model_sha256", "model_seed", "model_episode"):
                require(str(entry[key]) == line[key])
                result[key] = entry[key]
    rows.append(record("result",result,root.name,config["seconds"],stamp,
                       total_ms=statistics.mean(timings) if timings else None))
    return [dict(r,origin="archive",version=1) for r in rows]


def scan(seen):
    for path in sorted(Path("/archive").glob("*/manifest.json")):
        root = path.parent
        try:
            fingerprint = (path.stat().st_mtime_ns,(root/"runs.csv").stat().st_mtime_ns)
            if seen.get(path)==fingerprint:
                continue
            manifest = load(path)
            lines = {r["folder"]:r for r in read(root/"runs.csv")}
        except (ValueError,KeyError,OSError) as exc:
            print("Atlandı",root,exc,flush=True)
            continue
        seen[path] = fingerprint
        for entry in manifest["runs"]:
            try:
                rows = archive(root,manifest,entry,lines[entry["folder"]])
            except (ValueError,KeyError,TypeError,OSError,IndexError) as exc:
                print("Atlandı",root,entry.get("folder"),exc,flush=True)
                continue
            insert(rows)
            print(root,entry["folder"],len(rows),flush=True)


if __name__=="__main__":
    seen = {}
    while True:
        scan(seen)
        if "--watch" not in sys.argv:
            break
        Path("/tmp/import-ready").touch()
        time.sleep(20)
