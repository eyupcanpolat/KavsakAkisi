"""Kafka kaynaklı Spark Structured Streaming. Tek makine ve tek sorgu."""
import json
import time
from analysis import PATH, analyze
from collections import Counter, defaultdict
from pathlib import Path

from pyspark.sql import SparkSession, functions as F

from streaming.producer import Sender
from streaming.schemas import BROKER, CONFIG, TOPICS, utc
from streaming.state import connect, expire


VALUES = """vehicle_count INT, halted_count INT, waiting_time_s DOUBLE,
            mean_speed_m_s DOUBLE, occupancy_pct DOUBLE"""
SCHEMA = f"""schema_version INT, event_id STRING, run_id STRING, scenario STRING,
    seed LONG, control_method STRING, total_steps INT, simulation_time_s DOUBLE,
    simulation_step INT, produced_at_utc STRING, junction_id STRING, signal_id STRING,
    current_plan STRING, current_phase INT, phase_state STRING, incident_active BOOLEAN,
    {VALUES}, lanes ARRAY<STRUCT<lane_id:STRING,edge_id:STRING,approach_id:STRING,
    length_m:DOUBLE, {VALUES}>>"""


sender = None


def process(batch, batch_id):
    global sender
    now = int(time.time())
    with connect(PATH) as db:
        if db.execute("SELECT 1 FROM commits WHERE batch=?", (batch_id,)).fetchone():
            return
        if sender is None:
            sender = Sender()
        expire(db, now)
        db.commit()
        groups = defaultdict(dict)
        counts = Counter()
        for result in analyze(batch).collect():
            key, name = result.bucket, result.approach
            if name == "error":
                error = json.loads(result.meta)
                counts["duplicate" if error["reason"] == "duplicate event_id" else "invalid"] += 1
                sender.send("dlq", key, dict(error, source=TOPICS["raw"], processed_at_utc=utc()))
            elif name == "state":
                groups[key][name] = json.loads(result.meta)
            else:
                groups[key][name] = {k:v for k,v in result.asDict().items()
                                     if k not in ("bucket","approach","meta")}
        for key in sorted(groups, key=lambda k: int(k.split(":")[2])):
            group = groups[key]
            state = group.pop("state")
            run, junction, *_ = key.split(":")
            db.execute("INSERT OR IGNORE INTO runs VALUES (?,?,?)", (run,state["identity"],now))
            pending = state.get("pending")
            for i, step in enumerate(state["steps"]):
                payload = json.dumps(pending[i]) if pending else None
                counts["unique"] += db.execute("INSERT OR IGNORE INTO samples VALUES (?,?,?,?,?)",
                    (f"{run}:{junction}:{step}",key,step,payload,now)).rowcount
            if not pending:
                db.execute("UPDATE samples SET payload=NULL WHERE bucket=?", (key,))
                total = group.pop("total")
                metric = dict(state["metric"], **total, approaches=group, processed_at_utc=utc())
                sender.send("metrics", f"{run}:{junction}", metric)
                counts["windows"] += 1
        sender.flush()
        db.execute("INSERT INTO commits VALUES (?,?)", (batch_id, now))
        pending_count = db.execute("SELECT COUNT(*) FROM samples WHERE payload IS NOT NULL").fetchone()[0]
    print(json.dumps(dict(batch_id=batch_id, pending=pending_count, **counts)), flush=True)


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
