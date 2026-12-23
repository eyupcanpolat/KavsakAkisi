"""Nihai deneyin sabit eğitim, doğrulama ve test protokolü."""
import argparse
from contextlib import closing, redirect_stdout
import json
import math
import platform
import re
import sqlite3
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from experiments import (KEYS, ROOT, SCENARIOS, SUMO_DIR, control_metrics, digest,
                         run, write_csv)
from monitoring.history import archive, digest as json_digest, read as csv_rows
from pilot import sumo_command
from metrics import mean as measured_mean
from rl import dqn, team, train
from rl.env import AGENTS
from rl.validation import CASES, rank, read, simulate, store
from scenario import prepare_scenario, replay

LEARNED = ("madqn", "qmix", "mappo")
METHODS = ("fixed", "threshold", *LEARNED)
SCENARIO_NAMES = ("S1", "S2", "S3")
TEST_SEEDS = (101, 202, 303)
VALIDATION_SEEDS = (511, 512)
EPISODES = 300
SAVE_EVERY = 10
LEGACY = {"madqn": ("pilot100", 10), "qmix": ("qmix100", 10), "mappo": ("mappo100", 30)}
# Known pre-fix sources for the compatible threshold clock migration.
PRE_CLOCK_FIX = {
    "control/controller.py": "78510e7014ed579a55e5754b0a87b700ee70e4714bf33821db582b57bf05f71d",
    "rl/final_experiment.py": "1630778016eecfa62d318b98307b135fc781c14f5122b2fcacd03b9b817f2efe",
}
PRE_VIEWER = {
    "pilot.py": "53d513cbf6b668a196a319dc05cc4676ed4d157e132112c1e6d0ae3627fa0e09",
    "rl/env.py": "de9ff360222d826ccff3467a16625d859cb0d5e4db8a11cf943278d13ef20a19",
    "rl/evaluate.py": "06c210d4af12075925d5b74b0206901ffa57234e95746b3483e1192c1109e38e",
    "rl/final_experiment.py": "c9f875ace8d7e8d38ff9b675680b29aef424f71d9a9630e746d4e2717b40f8e7",
}


def training_configs(seeds):
    configs = {}
    for method in LEARNED:
        cfg = read(ROOT / f"config/{'madqn100' if method == 'madqn' else method}.json")
        cfg.update(episodes=EPISODES, checkpoint_every=SAVE_EVERY)
        if method == "mappo":
            rollout = cfg["rollout_episodes"]
            updates = cfg["epochs"] * (12 * rollout // cfg["batch"])
            cfg.update(entropy_floor=0., entropy_decay_updates=(EPISODES // rollout - 1) * updates)
        else:
            cfg["explore_episodes"] = EPISODES
        for seed in seeds:
            configs[method, seed] = dict(cfg, seed=seed)
    first = configs["madqn", seeds[0]]
    if any(cfg[key] != first[key] for cfg in configs.values() for key in ("scenarios", "train", "reward")):
        raise ValueError("Eğitim profilleri, ödül ve trafik tohumları ortak olmalı")
    for cfg in configs.values():
        check_seeds(cfg)
    return configs


def check_seeds(cfg):
    forbidden = {*TEST_SEEDS, *VALIDATION_SEEDS}
    if (set(cfg["train"]) & forbidden or tuple(cfg["validation"]) != VALIDATION_SEEDS
            or {cfg["seed"] + i for i in range(len(AGENTS))} & forbidden):
        raise ValueError("Eğitim, doğrulama ve nihai test tohumlarının ayrımı bozuldu")


def checkpoint(path):
    return dqn.torch.load(path, map_location="cpu", weights_only=True)


def train_all(root, configs):
    for (method, seed), cfg in configs.items():
        out = root / "training" / method / str(seed)
        out.mkdir(parents=True, exist_ok=True)
        config_path = out / "requested.json"
        if config_path.exists() and read(config_path) != cfg:
            raise ValueError(f"Eğitim yapılandırması değişmiş: {out}")
        if not config_path.exists():
            store(config_path, cfg)
        last = out / "last.pt"
        resume = last if last.exists() else None
        start = 0
        if resume:
            data = checkpoint(last)
            start = data["episode"]
            if data["config"] != cfg or not 1 <= start <= EPISODES:
                raise ValueError(f"Uyumsuz eğitim kaydı: {last}")
            snap = out / f"episode_{start}.pt"
            if start % SAVE_EVERY == 0 and not snap.exists():
                train.snapshot(last, snap)
        if start < EPISODES:
            if method == "madqn":
                train.train(EPISODES, "cpu", config_path, resume, out)
            else:
                team.train(method, "cpu", out, EPISODES, resume, config_path, recoverable=True)
            data = checkpoint(last)
        # Son model kaydedildikten sonraki bir kesinti CSV yazımını yarıda bırakabilir.
        write_csv(out / "learning.csv", data["history"], ["episode", "agent"])


class MADQNPolicy:
    categorical = False

    def __init__(self, agents):
        self.agents = agents
        for agent in agents.values():
            agent.online.eval()

    def decide(self, junction, obs, mask):
        agent = self.agents[junction]
        return agent.choose(obs, mask), agent.online(agent.tensor(obs)).tolist()


def load_policy(path, method):
    if method == "madqn":
        data, agents = dqn.load(path, inference=True)
        return data, MADQNPolicy(agents)
    return team.load(path, method)


def export_policy(path, method, data):
    payload = {k: data[k] for k in ("config", "episode")}
    if method == "madqn":
        payload.update(version="madqn-policy-v1",
                       agents={j: {"online": a["online"]} for j, a in data["agents"].items()})
    else:
        payload.update(format="team-policy-v1",
                       weights={k: v for k, v in data["weights"].items() if k.startswith("local.")})
    temp = path.with_suffix(".tmp")
    dqn.torch.save(payload, temp)
    load_policy(temp, method)
    temp.replace(path)


def inputs(config, folder):
    return dict(network_sha256=digest(SUMO_DIR / config["network"]),
                config_sha256=digest(folder / "config.json"),
                routes_sha256=digest(folder / config["routes"]),
                demand_sha256=json_digest(config["demand"]),
                incident_sha256=json_digest(config["demand"].get("incident")))


def validation_rows(root, base, policy, identity):
    cache = root / "validation" / json_digest(identity)
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, seed in CASES:
        with TemporaryDirectory() as temp:
            config, folder = prepare_scenario(dict(base, seed=seed), SCENARIOS[name], Path(temp))
            key = dict(name=name, seed=seed, **inputs(config, folder), **identity)
            path = cache / f"{name}-{seed}.json"
            if path.exists():
                row = read(path)
                if any(row[k] != v for k, v in key.items()):
                    raise ValueError(f"Doğrulama girdileri değişmiş: {path}")
            else:
                print("Doğrulama", identity["method"], identity["model"], name, seed, flush=True)
                with path.with_suffix(".log").open("w", encoding="utf8") as log, redirect_stdout(log):
                    result = simulate(identity["method"], config, folder, policy)
                row = key | result
                store(path, row)
            rows.append(row)
    return rows


def select(root, base, configs, previous):
    frozen = root / "selection.json"
    if frozen.exists():
        return checked_selection(root)
    selected, scores = {}, []
    model_dir = root / "models"
    model_dir.mkdir(exist_ok=True)
    reference = validation_rows(root, base, None, dict(method="main", model=None))
    for method, (legacy_folder, legacy_episode) in LEGACY.items():
        legacy_path = previous / legacy_folder / f"episode_{legacy_episode}.pt"
        candidates = [(legacy_path, legacy_episode, None)]
        candidates += [(root / "training" / method / str(seed) / f"episode_{i}.pt", i, cfg)
                       for (name, seed), cfg in configs.items() if name == method
                       for i in range(SAVE_EVERY, EPISODES + 1, SAVE_EVERY)]
        best = None
        for path, episode, expected_cfg in candidates:
            checksum = digest(path)
            data, policy = load_policy(path, method)
            cfg = data["config"]
            check_seeds(cfg)
            if data["episode"] != episode or expected_cfg is not None and cfg != expected_cfg:
                raise ValueError(f"Aday checkpoint yapılandırması uyuşmuyor: {path}")
            spec = (cfg["reward"], policy, checksum)
            rows = validation_rows(root, base, spec, dict(method=method, model=checksum))
            row = dict(algorithm=method, checkpoint=str(path.resolve()), checkpoint_sha256=checksum,
                       seed=cfg["seed"], episode=episode, source="100" if expected_cfg is None else "300",
                       **validation_summary(rows))
            result = (row["teleports"], row["unfinished"], math.inf if row["P"] is None else row["P"])
            scores.append(row)
            if best is None or result < best:
                best = result
                model = model_dir / f"{method}.pt"
                export_policy(model, method, data)
                selected[method] = dict(row, training_config=cfg, weights=model.relative_to(root).as_posix(),
                                        model_sha256=digest(model))
    selection = dict(validation_seeds=list(VALIDATION_SEEDS), models=selected,
                     reason="Toplam teleport, toplam tamamlanmayan ve ortalama P sırasıyla en aza indirilir. "
                            "Eşit araç sayılarında ölçülebilen P tercih edilir. Tam eşitlikte eski aday, "
                            "ardından küçük ağ tohumu ve erken bölüm tercih edilir.",
                     formula="0.60 × genel bekleme + 0.25 × yan yol bekleme + 0.15 × P95",
                     main_reference=validation_summary(reference),
                     candidates=scores)
    write_csv(root / "validation_scores.csv", scores, ["algorithm", "checkpoint"])
    store(frozen, selection)
    return selection


def validation_summary(rows):
    teleports, unfinished, score = rank(rows)
    return dict(teleports=teleports, unfinished=unfinished, P=score if math.isfinite(score) else None,
                **{k: measured_mean([r[k] for r in rows if r[k] is not None])
                   for k in ("wait", "main", "side", "p95")})


def checked_selection(root):
    selection = read(root / "selection.json")
    if set(selection["models"]) != set(LEARNED) or selection["validation_seeds"] != list(VALIDATION_SEEDS):
        raise ValueError("Model seçimi eksik veya uyumsuz")
    for method, spec in selection["models"].items():
        if spec["weights"] != f"models/{method}.pt" or digest(root / spec["weights"]) != spec["model_sha256"]:
            raise ValueError(f"Sabitlenen ağırlıklar değişmiş: {method}")
    return selection


def pipeline(folder, method):
    if method in LEARNED:
        return dict(stream_scope="direct_traci")
    from control.controller import stats
    from streaming.verify import verify

    verification = folder / "verification.json"
    verified = read(verification) if verification.exists() else verify(folder)
    producer = read(folder / "producer.json")
    if (verified["run_id"] != producer["run_id"] or verified["duplicates"]
            or verified["unique_processed"] != producer["raw"] or not producer["success"]):
        raise ValueError(f"Akış doğrulaması tutarsız: {folder}")
    result = dict(stream_scope="kafka_spark", raw_per_s=producer["raw_per_s"],
                  spark_windows=verified["windows"], spark_unique_records=verified["unique_processed"],
                  spark_clock_negative=verified["from_last_ms"]["negative"],
                  spark_last_mean_ms=verified["from_last_ms"]["mean"],
                  spark_last_p95_ms=verified["from_last_ms"]["p95"])
    if method == "threshold":
        control = read(folder / "control.json")
        latencies = csv_rows(folder / "latency.csv")
        result.update(stream_scope="kafka_spark_control", unique_per_s=control["unique_per_s"],
                      windows_per_s=control["windows_per_s"])
        for field in ("total_ms", "verified_total_ms"):
            measured = [float(r[field]) for r in latencies if r.get(field)]
            if measured:
                values = stats(measured)
                result.update({f"{field}_{k}": values[k] for k in ("n", "mean", "p95")})
    return result


def artifact_hashes(folder, method):
    names = ["summary.json", "junctions.csv", "trips.xml", "stops.csv", "emissions.xml"]
    if (folder / "events.csv").exists():
        names.append("events.csv")
    if method in LEARNED:
        names += ["policy.json", f"{method}.csv"]
    else:
        names += ["producer.json", "verification.json"]
        if method == "threshold":
            names += ["control.json", "decisions.csv", "control_actions.csv", "latency.csv"]
    return {n: digest(folder / n) for n in names}


def verify_run(root, entry, ids, model_sha):
    folder = (root / entry["folder"]).resolve()
    if (root not in folder.parents or entry["status"] != "ok"
            or any(entry[k] != v for k, v in ids.items()) or entry.get("model_sha256") != model_sha):
        raise ValueError(f"Geçersiz koşu kimliği: {folder}")
    cfg = read(folder / "config.json")
    if (inputs(cfg, folder) != ids or entry["artifacts"] != artifact_hashes(folder, entry["control"])
            or any(entry[k] != v for k, v in read(folder / "summary.json").items())):
        raise ValueError(f"Koşu çıktıları değişmiş: {folder}")


def evaluate(root, base, selection):
    entries = []
    state = root / "state"
    state.mkdir(exist_ok=True)
    for name in SCENARIO_NAMES:
        for seed in TEST_SEEDS:
            pair = state / f"{name}-{seed}-input.json"
            if pair.exists():
                source = root / read(pair)["folder"]
                config = read(source / "config.json")
                ids = inputs(config, source)
                if ids != read(pair)["inputs"]:
                    raise ValueError(f"Eşleştirme girdisi değişmiş: {source}")
            else:
                config, source = prepare_scenario(dict(base, seed=seed), SCENARIOS[name], root / "inputs")
                ids = inputs(config, source)
                store(pair, dict(folder=source.relative_to(root).as_posix(), inputs=ids))
            for method in METHODS:
                key = dict(scenario=name, seed=seed, control=method)
                path = state / f"{name}-{seed}-{method}.json"
                pending = path.with_suffix(".simulated")
                spec = selection["models"].get(method)
                model = root / spec["weights"] if spec else None
                model_sha = spec["model_sha256"] if spec else None
                if model and digest(model) != model_sha:
                    raise ValueError(f"Sabitlenen model değişmiş: {model}")
                completed = path.exists()
                if completed:
                    entry = read(path)
                else:
                    if pending.exists():
                        folder = root / read(pending)["folder"]
                    else:
                        cfg, folder = replay(source)
                        if inputs(cfg, folder) != ids:
                            raise ValueError(f"Eşleştirme girdileri farklı: {folder}")
                        print("Nihai test", name, seed, method, flush=True)
                        with (folder / "run.log").open("w", encoding="utf8") as log, redirect_stdout(log):
                            run(cfg, folder, control=method, scenario=name, model=model, kafka=model is None)
                        store(pending, dict(folder=folder.relative_to(root).as_posix()))
                    entry = dict(key, **ids, phase="final", folder=folder.relative_to(root).as_posix(), status="ok")
                    entry.update(read(folder / "summary.json"))
                    entry.update(pipeline(folder, method))
                    if spec:
                        policy = read(folder / "policy.json")
                        if policy["model_sha256"] != model_sha or policy["epsilon"] != 0:
                            raise ValueError(f"Politika doğrulaması başarısız: {folder}")
                        entry.update(model_sha256=model_sha, model_seed=spec["seed"], model_episode=spec["episode"],
                                     changes=policy["changes"])
                    else:
                        entry.update(control_metrics(folder) if method == "threshold" else dict(changes=0))
                    entry["artifacts"] = artifact_hashes(folder, method)
                if any(entry[k] != v for k, v in key.items()):
                    raise ValueError(f"Koşu anahtarı uyuşmuyor: {path}")
                verify_run(root, entry, ids, model_sha)
                if not completed:
                    store(path, entry)
                entries.append(entry)
    return entries


def provenance(base, configs, previous):
    sumo = subprocess.check_output([sumo_command(base, ROOT, False, None)[0], "--version"], text=True)
    files = [ROOT / "config/pilot.json", ROOT / "config/control.json", ROOT / "config/streaming.json",
             ROOT / base["routes"], *SCENARIOS.values(), *sorted((ROOT / "config/diagnostics").glob("*.json"))]
    implementation = [ROOT / name for name in ("pilot.py", "metrics.py", "scenario.py", "incident.py")]
    for directory in ("rl", "control", "streaming", "spark"):
        implementation.extend(sorted((ROOT / directory).glob("*.py")))
    return dict(phase="final", step_s=1, device="cpu", episodes=EPISODES,
                python=platform.python_version(), torch=str(dqn.torch.__version__), sumo=sumo,
                scenarios=list(SCENARIO_NAMES), seeds=list(TEST_SEEDS), base=base,
                network_sha256=digest(SUMO_DIR / base["network"]),
                files={p.relative_to(ROOT).as_posix(): digest(p) for p in files + implementation},
                training=[dict(algorithm=m, config=c) for (m, _), c in configs.items()],
                prior_checkpoints=str(previous.resolve()))


def record_protocol(path, protocol):
    if path.exists():
        previous = read(path)
        revisions = previous.pop("compatible_revisions", [])
        if previous == protocol:
            return dict(protocol, compatible_revisions=revisions) if revisions else protocol
        clock = dict(reason="threshold_receiver_monotonic_deadline", previous_files=PRE_CLOCK_FIX)
        viewer = dict(reason="optional_read_only_3d_viewer", previous_files=PRE_VIEWER)
        before_viewer = dict(protocol, files=protocol["files"] | PRE_VIEWER)
        before_fix = dict(protocol, files=before_viewer["files"] | PRE_CLOCK_FIX)
        if previous == before_viewer and revisions == [clock]:
            revisions = [clock, viewer]
        elif previous == before_fix and not revisions:
            revisions = [clock, viewer]
        else:
            raise ValueError("Deney protokolü değişmiş. Yeni bir deney kimliği kullanın.")
        protocol = dict(protocol, compatible_revisions=revisions)
    store(path, protocol)
    return protocol


def package(root):
    selected = checked_selection(root)
    target = root / "selected-models.zip"
    temp = target.with_suffix(".tmp")
    with ZipFile(temp, "w", compression=ZIP_DEFLATED) as output:
        for spec in selected["models"].values():
            output.write(root / spec["weights"], spec["weights"])
        output.writestr("models.json", json.dumps(selected["models"], indent=2, ensure_ascii=False))
    temp.replace(target)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("train", "select", "evaluate", "all", "package"))
    cli.add_argument("--id", default="final-v1")
    cli.add_argument("--init-seeds", nargs="+", type=int, default=[731])
    cli.add_argument("--prior", type=Path, default=ROOT / "outputs/rl")
    args = cli.parse_args()
    if not re.fullmatch(r"final-[A-Za-z0-9_-]+", args.id):
        cli.error("--id final- ile başlamalı")
    seeds = sorted(set(args.init_seeds))
    if any(seed < 0 or seed > 2147483645 for seed in seeds):
        cli.error("Ağ tohumu 0–2147483645 aralığında olmalı")
    root = (ROOT / "outputs/experiments" / args.id).resolve()
    root.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(root / "workflow.sqlite", timeout=0)) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        if args.stage == "package":
            package(root)
            return
        dqn.torch.set_num_threads(1)
        base = read(ROOT / "config/pilot.json")
        configs = training_configs(seeds)
        protocol = record_protocol(root / "reproducibility.json", provenance(base, configs, args.prior))
        if args.stage in ("select", "all") and not (root / "selection.json").exists():
            for folder, episode in LEGACY.values():
                prior = args.prior / folder / f"episode_{episode}.pt"
                if not prior.is_file():
                    raise FileNotFoundError(f"Önceki aday gerekli: {prior}. docs/final-experiment.md dosyasına bakın.")
        if args.stage in ("train", "all"):
            from rl.final_report import training_charts
            train_all(root, configs)
            training_charts(root)
        if args.stage in ("select", "all"):
            from rl.final_report import model_report
            model_report(root, select(root, base, configs, args.prior))
            package(root)
        if args.stage in ("evaluate", "all"):
            from rl.final_report import generate, model_report
            selection = checked_selection(root)
            model_report(root, selection)
            runs = evaluate(root, base, selection)
            manifest = dict(protocol, runs=runs)
            temporary = root / "runs.tmp"
            write_csv(temporary, runs, KEYS + ["status"])
            for entry, row in zip(runs, csv_rows(temporary), strict=True):
                archive(root, manifest, entry, row)
            runs_path = root / "runs.csv"
            if not runs_path.exists() or digest(temporary) != digest(runs_path):
                temporary.replace(runs_path)
            else:
                temporary.unlink()
            generate(root, runs, selection)
            if not (root / "manifest.json").exists():
                store(root / "manifest.json", manifest)
            print(root / "report.md")


if __name__ == "__main__":
    main()
