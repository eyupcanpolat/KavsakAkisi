"""Yerel Compose kümesi üzerinde gerçek akış kabul testi."""
import argparse
import contextlib
import json
import subprocess
import time
import uuid

from pilot import ROOT, run
from scenario import prepare_scenario
from streaming.producer import Sender
from streaming.schemas import TOPICS, utc
from streaming.verify import assert_equal, consume, verify


def compose(*args):
    subprocess.run(["docker", "compose", *args], cwd=ROOT, check=True, timeout=180)


def check_restart(source):
    # 2 adımlık ayrı doğrulama koşusu. Birinci örnek checkpoint öncesinde kalır.
    record = json.loads((source / "raw_example.json").read_text())
    token = "test-" + uuid.uuid4().hex
    key = token + ":K1"
    record.update(run_id=token, scenario="integration-test", total_steps=2, simulation_step=1, simulation_time_s=1,
                  event_id=key+":1", produced_at_utc=utc())
    sender = Sender()
    sender.send("raw", key, record)
    sender.send("raw", key, record)
    sender.client.produce(TOPICS["raw"], key=key.encode(), value=(token + "-invalid-json").encode())
    sender.flush()
    reasons = set()

    def rejected(msg, data):
        if token in str(data.get("raw")):
            reasons.add(data["reason"])
        return len(reasons) == 2 and "duplicate event_id" in reasons

    consume(["dlq"], rejected)
    print("DLQ", token, reasons, flush=True)
    # Veritabanı işlemi ve Spark commit dosyasının tamamlanmasını bekle.
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        check = subprocess.run(["docker", "compose", "exec", "-T", "spark", "python3", "-c",
            "import sqlite3,pathlib; db=sqlite3.connect('/state/windows.sqlite'); "
            "b=db.execute('select max(batch) from commits').fetchone()[0]; "
            f"assert db.execute('select count(*) from samples where event=?',('{key}:1',)).fetchone()[0]==1; "
            "assert pathlib.Path('/state/checkpoint/commits/'+str(b)).exists()"], cwd=ROOT, timeout=15)
        if check.returncode == 0:
            break
        time.sleep(1)
    else:
        raise TimeoutError("Checkpoint doğrulanamadı.")
    compose("restart", "spark")
    record.update(simulation_step=2, simulation_time_s=2, event_id=key+":2", produced_at_utc=utc())
    sender.send("raw", key, record)
    sender.flush()

    def recovered(msg, data):
        if data.get("run_id") != token:
            return False
        assert_equal(data["sample_count"], 2, "Checkpoint örnek sayısı")
        return True

    consume(["metrics"], recovered)
    print("Checkpoint sonrası iki örnekli pencere doğrulandı.", flush=True)


def check_outage():
    compose("stop", "spark", "kafka")
    try:
        try:
            Sender()
        except RuntimeError as exc:
            if "Kafka bağlantısı" not in str(exc):
                raise
            print("Beklenen bağlantı hatası", exc, flush=True)
        else:
            raise AssertionError("Broker kapalıyken bağlantı başarılı oldu.")
    finally:
        compose("up", "-d", "--wait", "--wait-timeout", "150")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--restart", action="store_true", help="DLQ ve Spark checkpoint testi")
    parser.add_argument("--outage", action="store_true", help="Proje brokerını geçici olarak durdur")
    args = parser.parse_args()
    base = json.loads((ROOT / "config/pilot.json").read_text(encoding="utf-8"))
    for scenario in ("S1", "S2", "S3"):
        config, folder = prepare_scenario(base, ROOT / "config/scenarios" / (scenario+".json"), ROOT / "outputs")
        print(scenario, folder, flush=True)
        with (folder / "integration.log").open("w", encoding="utf-8") as file, contextlib.redirect_stdout(file):
            run(config, folder, kafka=True, scenario=scenario)
        verify(folder)
    if args.restart:
        check_restart(folder)
    if args.outage:
        check_outage()


if __name__ == "__main__":
    main()
