import json
import os
from datetime import datetime, timezone
from pathlib import Path

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config/streaming.json").read_text())
TOPICS = CONFIG["topics"]
BROKER = os.getenv("KAFKA_BOOTSTRAP_SERVERS", CONFIG["broker"])


def utc():
    return datetime.now(timezone.utc).isoformat()


def encode(record):
    return json.dumps(record, allow_nan=False, separators=(",", ":")).encode()
