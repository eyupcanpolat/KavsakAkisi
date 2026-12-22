"""Sıralı SUMO deneyleri ve eşleştirilmiş senaryo karşılaştırmaları."""
import argparse
import contextlib
import csv
import hashlib
import json
import os
import platform
import statistics as st
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from metrics import junction_metrics, read_junctions, throughput
from pilot import LEARNED, FIXED, ROOT, SUMO_DIR, run
from report import write_report, paired_report
from scenario import new_folder, prepare_scenario, replay

SCENARIOS = {p.stem: p for p in sorted((ROOT / "config/scenarios").glob("*.json"))}
PAIRS = tuple("fixed-"+m for m in LEARNED)
KEYS = ["scenario", "seed", "control"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, rows, fields):
    columns = list(dict.fromkeys(fields + [key for row in rows for key in row]))
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def statistics(values):
    return {"n": len(values), "mean": st.mean(values) if values else None,
            "sd": st.stdev(values) if len(values) > 1 else None,
            "min": min(values, default=None), "max": max(values, default=None)}


def change(base, value):
    return 100 * (value - base) / base if base else None


def summarize(runs, scenarios, seeds, control):
    valid = {(r["scenario"], r["seed"]): r for r in runs if r["status"] == "ok"}
    fields = sorted({k for r in valid.values() for k, v in r.items()
                     if k not in KEYS and isinstance(v, (float, int))})
    summary, comparison = [], []
    for scenario in scenarios:
        for metric in fields:
            values = {seed: valid[scenario, seed][metric] for seed in seeds
                      if (scenario, seed) in valid and valid[scenario, seed].get(metric) is not None}
            key = dict(scenario=scenario, control=control, metric=metric)
            summary.append(key | {"expected": len(seeds)} | statistics(list(values.values())))
            if scenario == "S1" or "S1" not in scenarios:
                continue
            paired = [seed for seed in values if valid.get(("S1", seed), {}).get(metric) is not None]
            if paired:
                base = st.mean(valid["S1", s][metric] for s in paired)
                value = st.mean(values[s] for s in paired)
                comparison.append(key | dict(reference="S1", n=len(paired), seeds=" ".join(map(str, paired)),
                                             baseline=base, mean=value, difference=value-base,
                                             change_pct=change(base, value)))
    return summary, comparison


def windows(demand, boundaries):
    active = demand["demand_seconds"]
    end = active + demand["clearance_seconds"]
    points = [0, *sorted(t for t in boundaries if 0 < t < active), active]
    for start, stop in zip(points, points[1:]):
        yield start, stop
    if active < end:
        yield active, end


def breakdown(folder, config, key, boundaries):
    demand = config["demand"]
    active = demand["demand_seconds"]
    rows = read_junctions(folder)
    arrivals = [float(t.get("arrival")) for t in ET.parse(folder / "trips.xml").findall("tripinfo")]
    periods, junctions = [], []
    events = demand.get("increases", []) + ([demand["incident"]] if "incident" in demand else [])
    for start, end in windows(demand, boundaries):
        sample = [r for r in rows if start < int(r["time_s"]) <= end]
        phase = "normal"
        if start >= active:
            phase = "boşalma"
        elif any(e["start"] <= start < e["end"] for e in events):
            phase = "bozulma" if "incident" in demand else "yoğunluk"
        elif any(start >= e["end"] for e in events):
            phase = "toparlanma"
        window = key | dict(start_s=start, end_s=end, phase=phase)
        periods.append(window | throughput(arrivals, start, end) | junction_metrics(sample))
        for name in config["signals"]:
            junctions.append(window | dict(junction=name, scope="period") |
                             junction_metrics([r for r in sample if r["junction"] == name]))
    for name in config["signals"]:
        sample = [r for r in rows if r["junction"] == name and int(r["time_s"]) <= active]
        junctions.append(key | dict(start_s=0, end_s=active, junction=name, scope="active") |
                         junction_metrics(sample))
    return periods, junctions


def batch(scenarios, seeds, control=FIXED, outputs=ROOT / "outputs", model=None):
    if control == "both":
        return paired(scenarios, seeds, outputs)
    if control in (*LEARNED,*PAIRS) and (not model or not Path(model).is_file()):
        raise FileNotFoundError("Öğrenilmiş politika için --model gerekli")
    if control in PAIRS:
        target = new_folder(outputs/"experiments")
        base = json.loads((ROOT/"config/pilot.json").read_text())
        runs = []
        for seed in seeds:
            for name in scenarios:
                runs.extend(pair_job((name,seed,target,base), model,control.split("-")[1]))
                write_csv(target/"runs.csv",runs,KEYS+["status","error"])
                (target/"manifest.json").write_text(json.dumps(dict(scenarios=scenarios,seeds=seeds,
                    base=base,runs=runs,control=control,step_s=1),indent=2),encoding="utf8")
                paired_report(target,runs)
        return target, all(r["status"]=="ok" for r in runs)
    if control not in (FIXED,"threshold",*LEARNED):
        raise ValueError("Desteklenmeyen kontrol yöntemi.")
    base = json.loads((ROOT / "config/pilot.json").read_text(encoding="utf-8"))
    target = new_folder(outputs / "experiments")
    binary = SUMO_DIR / "bin" / ("sumo.exe" if os.name == "nt" else "sumo")
    version = subprocess.check_output([binary, "--version"], text=True, errors="replace").splitlines()[0]
    demands = {}
    boundaries = set()
    for name in scenarios:
        try:
            demand = json.loads(SCENARIOS[name].read_text(encoding="utf-8"))
            demands[name] = demand
            events = list(demand.get("increases", []))
            if "incident" in demand:
                events.append(demand["incident"])
            for event in events:
                boundaries.update(t for t in (event["start"], event["end"]) if type(t) is int)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            # Yapılandırma hatasını ilgili koşunun hata kaydına bırak.
            continue
    entries = []
    manifest = dict(id=target.name, scenarios=scenarios, seeds=seeds, control=control,
                    python=platform.python_version(), sumo=version, step_s=1, base=base,
                    network_sha256=digest(SUMO_DIR / base["network"]),
                    source_routes_sha256=digest(ROOT / base["routes"]),
                    demands=demands, runs=entries)
    runs, periods, junctions = [], [], []
    for name in scenarios:
        for seed in seeds:
            key = dict(scenario=name, seed=seed, control=control)
            print(f"[{len(entries)+1}/{len(scenarios)*len(seeds)}] {name} | Seed {seed} | {control}", flush=True)
            entry = key.copy()
            try:
                config, folder = prepare_scenario(dict(base, seed=seed), SCENARIOS[name], target)
                entry.update(folder=folder.relative_to(target).as_posix(),
                             config_sha256=digest(folder / "config.json"),
                             routes_sha256=digest(folder / config["routes"]))
                with (folder / "run.log").open("w", encoding="utf-8") as log, contextlib.redirect_stdout(log):
                    if control in LEARNED:
                        run(config, folder, control=control, scenario=name, model=model)
                        policy = json.loads((folder/"policy.json").read_text())
                        entry.update(model_sha256=policy["model_sha256"], changes=policy["changes"])
                    else:
                        run(config, folder, control=control, scenario=name)
                metrics = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
                if control == "threshold":
                    metrics.update(control_metrics(folder))
                times, lanes = breakdown(folder, config, key, boundaries)
                periods.extend(times)
                junctions.extend(lanes)
                entry["status"] = "ok"
                runs.append(entry | metrics)
            except Exception as error:
                entry.update(status="failed", error=f"{type(error).__name__}: {error}")
                runs.append(entry)
                print(f"Başarısız koşu | {entry['error']}")
            entries.append(entry)
            (target / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                                  encoding="utf-8")
    summary, comparisons = summarize(runs, scenarios, seeds, control)
    write_csv(target / "runs.csv", runs, KEYS + ["status", "error"])
    write_csv(target / "summary.csv", summary, ["scenario", "control", "metric", "expected", "n"])
    write_csv(target / "comparison.csv", comparisons, ["scenario", "control", "metric", "reference", "n"])
    write_csv(target / "periods.csv", periods, KEYS + ["start_s", "end_s"])
    write_csv(target / "junctions_summary.csv", junctions, KEYS + ["junction", "scope", "start_s", "end_s"])
    write_report(target, manifest, runs, summary, comparisons, periods, junctions)
    if control == "threshold":
        from control.results import summarize as control_report
        control_report(target)
    return target, all(r["status"] == "ok" for r in runs)


def control_metrics(folder):
    data = json.loads((folder/"control.json").read_text())
    if not data["success"] or data["timeouts"]:
        raise RuntimeError("Kontrol tamamlanmadı")
    return {k:data[k] for k in ("decisions","requests","changes","timeouts","elapsed_s","rejected")}


def pair_job(args, model=None, learned="madqn"):
    name, seed, target, base = args
    pair = []
    source = None
    for method in (FIXED,learned if model else "threshold"):
        entry = dict(scenario=name, seed=seed, control=method, status="failed")
        try:
            if method == FIXED:
                config, source = prepare_scenario(dict(base,seed=seed),SCENARIOS[name],target)
                folder = source
            else:
                if source is None:
                    raise RuntimeError("Sabit koşu girdileri üretilemedi")
                config, folder = replay(source)
            entry.update(folder=folder.relative_to(target).as_posix(),
                         network_sha256=digest(SUMO_DIR/config["network"]),
                         config_sha256=digest(folder/"config.json"),
                         routes_sha256=digest(folder/config["routes"]),
                         demand_sha256=hashlib.sha256(json.dumps(config["demand"],sort_keys=True).encode()).hexdigest(),
                         incident_sha256=hashlib.sha256(json.dumps(config["demand"].get("incident"),sort_keys=True).encode()).hexdigest())
            if pair and any(entry[k]!=pair[0][k] for k in entry if k.endswith("_sha256")):
                raise ValueError("Girdiler farklı")
            print(name,seed,method,folder,flush=True)
            with (folder/"run.log").open("w",encoding="utf8") as log, contextlib.redirect_stdout(log):
                if model:
                    run(config,folder,control=method,scenario=name,model=model)
                else:
                    run(config,folder,control=method,scenario=name,kafka=True)
            entry.update(json.loads((folder/"summary.json").read_text()))
            entry.update(control_metrics(folder) if method=="threshold" else {"changes":0})
            if method in LEARNED:
                policy = json.loads((folder/"policy.json").read_text())
                entry.update(model_sha256=policy["model_sha256"], changes=policy["changes"])
            entry["status"]="ok"
        except Exception as exc:
            entry.update(error=repr(exc))
            print(entry,flush=True)
        pair.append(entry)
        write_csv(target/f"{name}-{seed}.csv",pair,KEYS+["status","error"])
    return pair


def paired(scenarios, seeds, outputs):
    target = new_folder(outputs/"experiments")
    base = json.loads((ROOT/"config/pilot.json").read_text())
    return complete_pairs(target, scenarios, seeds, base, [])


def complete_pairs(target, scenarios, seeds, base, runs):
    from concurrent.futures import ProcessPoolExecutor
    from control.results import summarize as control_report
    completed = {(r["scenario"],r["seed"]) for r in runs}
    pending = [(n,s,target,base) for s in seeds for n in scenarios if (n,s) not in completed]
    # İlk tohum bittikten sonra diğer eşleşmeler aynı Spark partisini paylaşabilir.
    groups = [[job for job in pending if job[1]==seeds[0]],
              [job for job in pending if job[1]!=seeds[0]]]
    for jobs in filter(bool,groups):
        with ProcessPoolExecutor(max_workers=min(6,len(jobs))) as pool:
            for pair in pool.map(pair_job,jobs):
                runs.extend(pair)
                write_csv(target/"runs.csv",runs,KEYS+["status","error"])
                (target/"manifest.json").write_text(json.dumps(dict(scenarios=scenarios,seeds=seeds,
                    base=base,runs=runs),indent=2),encoding="utf8")
                paired_report(target,runs)
                control_report(target)
        if any(r["status"]!="ok" for r in runs):
            return target,False
    return target,True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=["S1", "S2", "S3"])
    parser.add_argument("--seeds", nargs="+", type=int, default=None)
    parser.add_argument("--control", choices=[FIXED,"threshold","both",*LEARNED,*PAIRS], default=FIXED)
    parser.add_argument("--model", type=Path)
    args = parser.parse_args()
    if args.seeds is None:
        args.seeds = [511,512] if args.control in ("qmix","mappo","fixed-qmix","fixed-mappo") else [101,202,303]
    if args.control in (*LEARNED,*PAIRS) and (not args.model or not args.model.is_file()):
        parser.error("Öğrenilmiş politika için --model ile mevcut bir checkpoint belirtin.")
    if any(not 0 <= s <= 2147483647 for s in args.seeds):
        parser.error("Tohum 0 ile 2147483647 arasında olmalı.")
    path, ok = batch(list(dict.fromkeys(args.scenarios)), list(dict.fromkeys(args.seeds)), args.control, model=args.model)
    print(f"Rapor | {path / 'report.md'}")
    raise SystemExit(0 if ok else 1)
