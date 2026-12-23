"""Kafka'dan gerçek koşuyu okuyup CSV üzerinden bağımsız doğrulama yapar."""
import argparse
import csv
import json
import math
import statistics
import time
import uuid
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from confluent_kafka import Consumer, TopicPartition

from streaming.schemas import BROKER, CONFIG, TOPICS


def consume(names, accept, timeout=120):
    client = Consumer({"bootstrap.servers": BROKER, "group.id": "verify-" + uuid.uuid4().hex,
                       "enable.auto.commit": False, "auto.offset.reset": "earliest"})
    try:
        positions = []
        for name in names:
            for p in range(CONFIG["partitions"]):
                tp = TopicPartition(TOPICS[name], p)
                low, _ = client.get_watermark_offsets(tp, timeout=8)
                positions.append(TopicPartition(tp.topic, p, low))
        client.assign(positions)
        ends = None
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if ends is not None:
                offsets = client.position(positions)
                if all(tp.offset >= end or end == initial.offset
                       for tp, end, initial in zip(offsets, ends, positions)):
                    return
            msg = client.poll(0.4)
            if msg is None:
                continue
            if msg.error():
                raise RuntimeError(msg.error())
            try:
                data = json.loads(msg.value())
            except (ValueError, TypeError):
                continue
            if isinstance(data, dict) and accept(msg, data) and ends is None:
                # Hedef sayıya ulaştıktan sonra sıradaki olası tekrarları da denetle.
                ends = [client.get_watermark_offsets(tp, timeout=8)[1] for tp in positions]
        raise TimeoutError("Kafka kayıtları zamanında tamamlanmadı.")
    finally:
        client.close()


def assert_equal(actual, expected, label):
    if actual == expected:
        return
    if isinstance(actual, (float, int)) and isinstance(expected, (float, int)):
        if math.isclose(actual, expected, abs_tol=1e-8):
            return
    raise ValueError(f"{label}: {actual} != {expected}")


def check_csv(folder, raw, metrics, size, total):
    groups = defaultdict(list)
    with (folder / "junctions.csv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            second = int(row["time_s"])
            j = row["junction"]
            observed = raw[j, second]
            for field, column in [("vehicle_count","vehicles"), ("halted_count","halted"),
                                  ("waiting_time_s","waiting_s"), ("occupancy_pct","occupancy_pct"),
                                  ("mean_speed_m_s","mean_speed_m_s"), ("current_phase","phase")]:
                assert_equal(observed[field], float(row[column]) if row[column] else None, field)
            groups[j, (second-1)//size*size].append(row)
    assert_equal(len(groups), len(metrics), "Pencere sayısı")
    for (j, start), rows in groups.items():
        data = metrics[j, start]
        n = len(rows)
        cars = sum(int(r["vehicles"]) for r in rows)
        waiting = sum(float(r["waiting_s"]) for r in rows)
        speed = sum(float(r["mean_speed_m_s"] or 0)*int(r["vehicles"]) for r in rows)
        expected = dict(mean_queue=sum(int(r["halted"]) for r in rows)/n,
                        max_queue=max(int(r["halted"]) for r in rows),
                        mean_waiting=waiting/n, mean_waiting_per_vehicle=waiting/cars if cars else None,
                        mean_speed=speed/cars if cars else None, mean_vehicles=cars/n,
                        mean_occupancy=sum(float(r["occupancy_pct"]) for r in rows)/n,
                        window_end_s=min(start+size, total), sample_count=n)
        for k, v in expected.items():
            assert_equal(data[k], v, f"{j}/{start}/{k}")
        if set(data["approaches"]) != set(CONFIG["approaches"][j].values()):
            raise ValueError("Eksik yaklaşım")
        assert_equal(sum(a["mean_vehicles"] for a in data["approaches"].values()), cars/n, "Yaklaşım")
    return len(groups)


def latency(metrics, field):
    ms = sorted((datetime.fromisoformat(m["processed_at_utc"]) -
                 datetime.fromisoformat(m[field])).total_seconds()*1000 for m in metrics)
    return {"mean": statistics.mean(ms), "negative": sum(x < 0 for x in ms),
            **{f"p{q}": ms[math.ceil(q*len(ms)/100)-1] for q in (50, 95, 99)}}


def verify(folder):
    producer = json.loads((folder / "producer.json").read_text())
    run_id = producer["run_id"]
    raw, metrics, events = {}, {}, {}
    duplicates = []
    total = producer["total_steps"]
    size = CONFIG["window_seconds"]
    count = len(CONFIG["approaches"])
    expected = count*math.ceil(total/size)

    def accept(msg, data):
        if data.get("run_id") != run_id:
            return False
        for k in ("seed", "scenario", "control_method"):
            assert_equal(data[k], producer[k], k)
        if msg.topic() == TOPICS["raw"]:
            table, key = raw, (data["junction_id"], data["simulation_step"])
        elif msg.topic() == TOPICS["metrics"]:
            table, key = metrics, (data["junction_id"], data["window_start_s"])
        else:
            table, key = events, data["event_id"]
        if table is not events:
            assert_equal(msg.key().decode(), f"{run_id}:{key[0]}", "Mesaj anahtarı")
        if key in table:
            duplicates.append(str(key))
        table[key] = data
        return len(raw) == total*count and len(metrics) == expected and len(events) == producer["events"]

    consume(["raw","metrics","events"], accept)
    event_times = [(e["event_type"], e["simulation_time_s"]) for e in events.values() if e["success"]]
    wanted = [("run_start", 0)]
    if (folder / "events.csv").exists():
        with (folder / "events.csv").open(encoding="utf-8") as file:
            for row in csv.DictReader(file):
                wanted.append(("lane_closed" if row["action"]=="start" else "lane_opened", int(row["time_s"])))
                assert_equal(list(events.values())[len(wanted)-1]["affected_lane"], row["lane"], "Olay şeridi")
    assert_equal(event_times, wanted+[("run_end", total)], "Olaylar")
    checked = check_csv(folder, raw, metrics, size, total)
    report = dict(run_id=run_id, raw=len(raw), unique_processed=sum(m["sample_count"] for m in metrics.values()),
                  windows=len(metrics), checked=checked, events=event_times, duplicates=duplicates,
                  last_window_end=max(m["window_end_s"] for m in metrics.values()),
                  from_first_ms=latency(metrics.values(),"first_produced_at_utc"),
                  from_last_ms=latency(metrics.values(),"last_produced_at_utc"))
    example = max((r for r in raw.values() if r["junction_id"] == "K1"), key=lambda r: r["vehicle_count"])
    start = (example["simulation_step"] - 1)//size*size
    for name, record in [("raw_example", example), ("metric_example", metrics["K1",start]),
                         ("verification", report)]:
        temp = folder / (name+".tmp")
        temp.write_text(json.dumps(record, indent=2), encoding="utf-8")
        temp.replace(folder / (name+".json"))
    print(folder, report, flush=True)
    assert_equal(duplicates, [], "Tekrarlar")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    verify(parser.parse_args().folder)
