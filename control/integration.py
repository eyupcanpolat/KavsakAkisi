"""Gerçek Kafka kayıtlarını SUMO, kontrol ve Spark çıktılarıyla karşılaştır."""
import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from streaming.schemas import CONFIG, TOPICS
from streaming.verify import assert_equal, check_csv, consume
from streaming.windows import aggregate


def read(path):
    with path.open(encoding="utf8") as handle:
        return list(csv.DictReader(handle))


def check(target):
    folders = {}
    size = CONFIG["window_seconds"]
    expected = 0
    records = defaultdict(lambda: defaultdict(dict))
    for entry in read(target/"runs.csv"):
        if entry["status"] != "ok":
            raise ValueError(entry)
        folder = target/entry["folder"]
        producer = json.loads((folder/"producer.json").read_text())
        assert_equal(producer["success"],True,"producer")
        assert_equal(producer["acknowledged"],producer["produced"],"acks")
        folders[producer["run_id"]] = folder, producer
        n = len(CONFIG["approaches"])*math.ceil(producer["total_steps"]/size)
        expected += producer["raw"]+n*(2 if entry["control"]=="threshold" else 1)
    found = 0

    def accept(msg, data):
        nonlocal found
        run = data.get("run_id")
        if run not in folders:
            return False
        j = data["junction_id"]
        assert_equal(msg.key().decode(),f"{run}:{j}","key")
        producer = folders[run][1]
        for field in ("scenario","control_method","seed"):
            assert_equal(data[field],producer[field],field)
        topic = msg.topic()
        key = {TOPICS["raw"]:"simulation_step",TOPICS["metrics"]:"window_start_s",
               TOPICS["control"]:"source_window_start_s"}[topic]
        table = records[run][topic]
        index = j,data[key]
        if index in table:
            raise ValueError(f"Tekrar {run} {topic} {index}")
        table[index] = data
        found += 1
        return found >= expected

    consume(["raw","metrics","control"],accept,timeout=300)
    assert_equal(found,expected,"Kafka kayıtları")
    result = []
    initial = {}
    for run,(folder,p) in folders.items():
        raw, metrics, controls = [records[run][TOPICS[k]] for k in ("raw","metrics","control")]
        key = p["scenario"],p["seed"]
        signature = [(raw[j,1]["current_plan"],raw[j,1]["current_phase"],raw[j,1]["phase_state"])
                     for j in CONFIG["approaches"]]
        events = read(folder/"events.csv") if (folder/"events.csv").exists() else []
        assert_equal(initial.setdefault(key,(signature,events)),(signature,events),"initial state and events")
        checked = check_csv(folder,raw,metrics,size,p["total_steps"])
        for (j,start), metric in metrics.items():
            assert_equal(metric["current_plan"],raw[j,metric["window_end_s"]]["current_plan"],"feedback")
            reference = aggregate([json.dumps(raw[j,t]) for t in range(start+1,metric["window_end_s"]+1)])
            for name,values in reference["approaches"].items():
                for k,v in values.items():
                    assert_equal(metric["approaches"][name][k],v,f"{run}/{j}/{start}/{name}/{k}")
        count = 0
        if p["control_method"] == "fixed":
            assert_equal(len(controls),0,"fixed control")
        else:
            rows = read(folder/"decisions.csv")
            assert_equal(len(rows),checked,"CSV decisions")
            assert_equal(len(controls),checked,"Kafka decisions")
            actions = {r["decision_id"]:r for r in read(folder/"control_actions.csv")}
            applied = set()
            for row in rows:
                j = row["junction_id"]
                start = int(row["source_window_start_s"])
                d = controls[j,start]
                assert_equal(d["source_metric_id"],metrics[j,start]["metric_id"],"metric")
                assert_equal(d["approaches"],metrics[j,start]["approaches"],"observations")
                for k,v in d.items():
                    assert_equal(row[k],json.dumps(v) if isinstance(v,dict) else str(v),k)
                if row["status"] != "applied":
                    continue
                assert_equal(actions[d["decision_id"]],row,"action")
                t = int(row["applied_s"])
                assert_equal(row["verified"],"True","readback")
                assert_equal(raw[j,t]["current_phase"],0,"phase")
                assert_equal(raw[j,t]["phase_state"],row["state"],"state")
                boundary = int(float(row["next_switch_s"]))
                if boundary < p["total_steps"]:
                    assert_equal(raw[j,boundary]["current_phase"],0,"duration end")
                    assert_equal(raw[j,boundary+1]["current_phase"],1,"next phase")
                assert_equal(raw[j,t]["current_plan"],d["requested_plan"],"plan")
                assert_equal(raw[j,t-1]["current_plan"],d["current_plan"],"previous")
                assert_equal((t-1)%90,0,"boundary")
                if not d["source_window_end_s"] < t < p["total_steps"]:
                    raise ValueError("Geçiş zamanı")
                applied.add((j,t))
                if not (folder/"decision_example.json").exists():
                    (folder/"decision_example.json").write_text(json.dumps(d,indent=2),encoding="utf8")
            observed = {(j,t) for j,t in raw if t>1 and raw[j,t]["current_plan"]!=raw[j,t-1]["current_plan"]}
            assert_equal(observed,applied,"SUMO değişimleri")
            count = len(applied)
            assert_equal(count,json.loads((folder/"control.json").read_text())["changes"],"summary")
        result.append(dict(run_id=run,scenario=p["scenario"],seed=p["seed"],control=p["control_method"],
                           raw=len(raw),metrics=checked,decisions=len(controls),changes=count))
        print(result[-1],flush=True)
    (target/"integration.json").write_text(json.dumps(result,indent=2),encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target",type=Path)
    check(parser.parse_args().target)
