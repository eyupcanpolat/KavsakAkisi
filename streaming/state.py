"""Tek yerel Spark sürücüsünün eksik pencere ve tekrar kayıtları."""
import json
import sqlite3

from streaming.schemas import CONFIG
from streaming.windows import bounds, validate


def connect(path):
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS samples (
            event TEXT PRIMARY KEY, bucket TEXT, step INTEGER, payload TEXT, created INTEGER
        );
        CREATE INDEX IF NOT EXISTS by_window ON samples(bucket, step);
        CREATE TABLE IF NOT EXISTS runs (
            run TEXT PRIMARY KEY, identity TEXT, created INTEGER
        );
        CREATE TABLE IF NOT EXISTS commits (batch INTEGER PRIMARY KEY, created INTEGER);
    """)
    return db


def stage(db, row, now):
    validate(row)
    run = row["run_id"]
    identity = json.dumps([row[k] for k in ("scenario", "seed", "control_method", "total_steps")])
    db.execute("INSERT OR IGNORE INTO runs VALUES (?,?,?)", (run, identity, now))
    if db.execute("SELECT identity FROM runs WHERE run=?", (run,)).fetchone()[0] != identity:
        raise ValueError("Koşu parametreleri uyuşmuyor")
    step = row["simulation_step"]
    start, end = bounds(step, row["total_steps"], CONFIG["window_seconds"])
    bucket = f"{run}:{row['junction_id']}:{start}:{end}"
    inserted = db.execute("INSERT OR IGNORE INTO samples VALUES (?,?,?,?,?)",
                          (row["event_id"], bucket, step, json.dumps(row), now))
    if not inserted.rowcount:
        raise ValueError("duplicate event_id")
    samples = db.execute("SELECT payload FROM samples WHERE bucket=? ORDER BY step", (bucket,)).fetchall()
    if len(samples) == end - start:
        db.execute("UPDATE samples SET payload=NULL WHERE bucket=?", (bucket,))
        return [s[0] for s in samples]


def expire(db, now):
    cutoff = now - CONFIG["retention_ms"] // 1000
    for table in ("samples", "runs", "commits"):
        db.execute(f"DELETE FROM {table} WHERE created < ?", (cutoff,))
