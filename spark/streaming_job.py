"""Kafka kaynaklı Spark Structured Streaming. Tek makine ve tek sorgu."""
import json
import time
import math
from collections import Counter, defaultdict
from pathlib import Path

from pyspark.sql import SparkSession, functions as F

from streaming.producer import Sender
from streaming.schemas import BROKER, CONFIG, TOPICS, utc
from streaming.state import connect, expire, stage
from streaming.windows import aggregate

VALUES = """vehicle_count INT, halted_count INT, waiting_time_s DOUBLE,
            mean_speed_m_s DOUBLE, occupancy_pct DOUBLE"""
SCHEMA = f"""schema_version INT, event_id STRING, run_id STRING, scenario STRING,
    seed LONG, control_method STRING, total_steps INT, simulation_time_s DOUBLE,
    simulation_step INT, produced_at_utc STRING, junction_id STRING, signal_id STRING,
    current_plan STRING, current_phase INT, phase_state STRING, incident_active BOOLEAN,
    {VALUES}, lanes ARRAY<STRUCT<lane_id:STRING,edge_id:STRING,approach_id:STRING,
    length_m:DOUBLE, {VALUES}>>"""


def process(batch, batch_id):
    now = int(time.time())
    with connect("/state/windows.sqlite") as db:
        if db.execute("SELECT 1 FROM commits WHERE batch=?", (batch_id,)).fetchone():
            return
        expire(db, now)
        completed = []
        counts = Counter()
        by_run = defaultdict(Counter)
        sender = Sender()
        for item in batch.collect():
            raw = item.raw
            key = f"{item.partition}:{item.offset}"
            run = "_unknown"
            try:
                original = json.loads(raw)
                if isinstance(original, dict) and isinstance(original.get("run_id"), str):
                    run = original["run_id"][:128]
                if item.data is None or not isinstance(original, dict):
                    raise ValueError("JSON nesnesi gerekli")
                row = item.data.asDict(recursive=True)
                if any(k not in original or original[k] != v for k, v in row.items()):
                    raise ValueError("Eksik alan veya şema uyuşmazlığı")
                window = stage(db, row, now)
            except (TypeError, ValueError, KeyError, OverflowError, AttributeError, RecursionError) as exc:
                sender.send("dlq", key, dict(source=TOPICS["raw"], partition=item.partition,
                                             offset=item.offset, reason=str(exc), raw=raw, processed_at_utc=utc()))
                name = "duplicate" if str(exc) == "duplicate event_id" else "invalid"
                counts[name] += 1
                by_run[run][name] += 1
                continue
            counts["unique"] += 1
            by_run[run]["unique"] += 1
            if window:
                completed.append(window)
        if completed:
            # Pencere ve yaklaşım hesapları Spark görevlerinde çalışır.
            tasks = max(2, math.ceil(len(completed)/32))
            results = batch.sparkSession.sparkContext.parallelize(completed, tasks).map(aggregate).collect()
            for metric in results:
                sender.send("metrics", f"{metric['run_id']}:{metric['junction_id']}", metric)
                by_run[metric["run_id"]]["windows"] += 1
        sender.flush()
        db.execute("INSERT INTO commits VALUES (?,?)", (batch_id, now))
        pending = db.execute("SELECT COUNT(*) FROM samples WHERE payload IS NOT NULL").fetchone()[0]
    print(json.dumps(dict(batch_id=batch_id, read=sum(counts.values()), windows=len(completed),
                          pending=pending, runs=by_run, **counts)), flush=True)


def main():
    spark = (SparkSession.builder.appName("KavsakAkisi")
             .config("spark.sql.shuffle.partitions", "3")
             .config("spark.ui.enabled", "false").getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    source = (spark.readStream.format("kafka")
              .option("kafka.bootstrap.servers", BROKER)
              .option("subscribe", TOPICS["raw"]).option("startingOffsets", "earliest")
              .option("maxOffsetsPerTrigger", CONFIG["batch_limit"]).load())
    parsed = source.selectExpr("partition", "offset", "CAST(value AS STRING) AS raw")
    parsed = parsed.withColumn("data", F.from_json("raw", SCHEMA))
    query = (parsed.writeStream.option("checkpointLocation", "/state/checkpoint")
             .trigger(processingTime=f"{CONFIG['trigger_seconds']} seconds")
             .foreachBatch(process).start())
    while not query.awaitTermination(3):
        Path("/tmp/ready").touch()


if __name__ == "__main__":
    main()
