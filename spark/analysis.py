"""Yerel Spark işçileri kalıcı durumu yalnız okur. Tek yazıcı foreachBatch."""
import json
import sqlite3
from collections import defaultdict
from contextlib import closing

from pyspark.sql import functions as F
from streaming.schemas import CONFIG
from streaming.windows import validate, snapshot

PATH = "/state/windows.sqlite"
FIELDS = "bucket string, approach string, meta string, queue int, cars int, waiting double, speed double, occupancy double, lane_count int, length double"


def prepare(items):
    # Aynı koşunun bütün kayıtları aynı görevde. Yeniden yürütme yan etkisiz.
    buckets = defaultdict(dict)
    identities = {}
    with closing(sqlite3.connect(f"file:{PATH}?mode=ro", uri=True)) as db:
        for item in items:
            try:
                row = item.data.asDict(recursive=True)
                original = json.loads(item.raw)
                if not isinstance(original, dict) or any(original[k] != v for k, v in row.items()):
                    raise ValueError("Şema uyuşmazlığı")
                validate(row)
                run = row["run_id"]
                identity = json.dumps([row[k] for k in ("scenario","seed","control_method","total_steps")])
                if run not in identities:
                    existing = db.execute("SELECT identity FROM runs WHERE run=?", (run,)).fetchone()
                    identities[run] = existing[0] if existing else identity
                if identities[run] != identity:
                    raise ValueError("Koşu parametreleri uyuşmuyor")
                start, end = item.start, item.end
                key = f"{run}:{row['junction_id']}:{start}:{end}"
                step = row["simulation_step"]
                if key not in buckets:
                    for t, payload in db.execute("SELECT step,payload FROM samples WHERE bucket=?", (key,)):
                        buckets[key][t] = json.loads(payload) if payload else None
                if step in buckets[key]:
                    raise ValueError("duplicate event_id")
                buckets[key][step] = row
            except (TypeError, ValueError, KeyError, OverflowError, AttributeError, RecursionError) as exc:
                error = dict(partition=item.partition, offset=item.offset, reason=str(exc), raw=item.raw)
                yield (f"{item.partition}:{item.offset}", "error", json.dumps(error), *([None]*7))

    for key, samples in buckets.items():
        run, junction, start, end = key.split(":")
        steps = sorted(samples)
        rows = [samples[t] for t in steps]
        if None in rows:
            continue  # Tamamlanmış pencere için yalnız tekrar geldi.
        state = dict(identity=identities[run], steps=steps)
        if len(rows) != int(end)-int(start):
            state["pending"] = rows
        else:
            last = rows[-1]
            state["metric"] = {k:last[k] for k in ("schema_version","run_id","scenario","seed",
                "control_method","junction_id","signal_id","current_plan","total_steps")}
            state["metric"].update(metric_id=key, window_start_s=int(start), window_end_s=int(end),
                first_produced_at_utc=rows[0]["produced_at_utc"], last_produced_at_utc=last["produced_at_utc"],
                incident_active=any(r["incident_active"] for r in rows))
            for row in rows:
                groups = defaultdict(list)
                for lane in row["lanes"]:
                    groups[lane["approach_id"]].append(lane)
                groups["total"] = row["lanes"]
                for name, lanes in groups.items():
                    value = snapshot(lanes)
                    yield (key, name, None, value["halted_count"], value["vehicle_count"],
                           value["waiting_time_s"], value["mean_speed_m_s"] or 0.,
                           value["occupancy_pct"], len(lanes), sum(l["length_m"] for l in lanes))
        yield (key, "state", json.dumps(state), *([None]*7))


def analyze(batch):
    width = CONFIG["window_seconds"]
    data = (batch.withColumn("start", (F.floor((F.col("data.simulation_step")-1)/width)*width).cast("int"))
            .withColumn("end", F.least(F.col("start")+width, F.col("data.total_steps")))
            .repartition(2, "data.run_id").sortWithinPartitions("partition", "offset"))
    values = batch.sparkSession.createDataFrame(data.rdd.mapPartitions(prepare), FIELDS)
    cars = F.sum("cars")
    return values.groupBy("bucket", "approach").agg(
        F.first("meta").alias("meta"), F.count("*").alias("sample_count"),
        F.avg("queue").alias("mean_queue"), F.max("queue").alias("max_queue"),
        F.avg("waiting").alias("mean_waiting"), (F.sum("waiting")/cars).alias("mean_waiting_per_vehicle"),
        (F.sum(F.col("speed")*F.col("cars"))/cars).alias("mean_speed"),
        F.avg("occupancy").alias("mean_occupancy"), F.avg("cars").alias("mean_vehicles"),
        F.first("lane_count").alias("lane_count"), F.first("length").alias("length_m"))
