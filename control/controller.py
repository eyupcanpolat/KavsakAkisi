"""TraCI sahibi süreçte sınırlı bekleme ve doğrulanmış plan geçişleri."""
import csv
import json
import math
import statistics
import time
from collections import Counter
from datetime import datetime

import traci
from confluent_kafka import Consumer, TopicPartition
from control.signal_plans import CFG, PLANS, install, switch
from streaming.schemas import CONFIG, TOPICS, BROKER, utc
from streaming.windows import bounds


def ms(end, start):
    return (datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()*1000


def stats(values):
    values = sorted(values)
    if values:
        return dict(n=len(values), mean=statistics.mean(values),
                    **{f"p{q}":values[math.ceil(q*len(values)/100)-1] for q in (50,95,99)})


def save(folder, name, rows):
    with (folder/name).open("w", newline="", encoding="utf8") as out:
        writer = csv.DictWriter(out, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        for row in rows:
            writer.writerow({k:json.dumps(v) if isinstance(v,dict) else v for k,v in row.items()})


def validate(d, base, plans, second, seen):
    j = d["junction_id"]
    start, end = bounds(second,base["total_steps"],CONFIG["window_seconds"])
    metric = f"{base['run_id']}:{j}:{start}:{end}"
    if (any(d[k] != base[k] for k in ("schema_version","run_id","scenario","seed","control_method"))
            or d["control_method"] != "threshold" or j not in plans
            or d["current_plan"] != plans[j] or d["requested_plan"] not in PLANS
            or d["source_metric_id"] != metric or d["decision_id"] != metric+":threshold"
            or d["source_window_start_s"] != start or d["source_window_end_s"] != second or end != second
            or d["traffic_level"] not in ("LOW","MEDIUM","HIGH") or not d["reason"]):
        raise ValueError("identity/plan/window")
    if d["decision_id"] in seen:
        raise ValueError("duplicate_decision")
    for field in ("decision_at_utc","expires_at_utc","processed_at_utc",
                  "first_produced_at_utc","last_produced_at_utc"):
        if datetime.fromisoformat(d[field]).utcoffset() is None:
            raise ValueError(f"invalid_timestamp:{field}")
    # Both lifetime timestamps come from the decision service. The receiver's
    # clock is independent, so boundary() enforces freshness for the live window.
    if not 0 < ms(d["expires_at_utc"],d["decision_at_utc"]) <= CFG["ttl_s"]*1000+0.001:
        raise ValueError("decision_lifetime")
    change = d["requested_plan"] != d["current_plan"]
    if change:
        if d["decision_type"] not in ("CHANGE_PLAN","PREVENT_STARVATION") or d["consecutive"] < CFG["consecutive"]:
            raise ValueError("invalid change")
    elif d["decision_type"] not in ("KEEP_CURRENT","WAIT_HYSTERESIS","WAIT_MIN_INTERVAL"):
        raise ValueError("invalid keep")


class Controller:
    def __init__(self, stream, signals, folder):
        self.stream = stream
        self.start = time.monotonic()
        self.base, self.signals, self.folder = stream.base, signals, folder
        self.client = Consumer({"bootstrap.servers":BROKER, "group.id":self.base["run_id"],
                                "enable.auto.commit":False, "auto.offset.reset":"error"})
        self.plans = dict.fromkeys(signals,"fixed")
        self.last = dict.fromkeys(signals,0)
        self.active = {j:Counter(dict.fromkeys(PLANS,0)) for j in signals}
        self.seen, self.pending = set(), {}
        self.rows, self.errors = [], []
        self.timeouts = 0

    def setup(self):
        positions = []
        for i in range(CONFIG["partitions"]):
            tp = TopicPartition(TOPICS["control"],i)
            tp.offset = self.client.get_watermark_offsets(tp, timeout=8)[1]
            positions.append(tp)
        self.client.assign(positions)
        for j, signal in self.signals.items():
            install(j, signal)

    def boundary(self, run, second):
        until = time.monotonic()+CFG["timeout_s"]
        waiting = set(self.signals)
        while waiting:
            remaining = until-time.monotonic()
            if remaining <= 0:
                self.timeouts += 1
                raise TimeoutError(f"{run}/{second} missing {sorted(waiting)}")
            msg = self.client.poll(min(remaining,0.5))
            if msg is None or time.monotonic() >= until:
                continue
            if msg.error():
                raise RuntimeError(msg.error())
            received = utc()
            try:
                d = json.loads(msg.value())
                if not isinstance(d,dict):
                    raise ValueError("invalid_payload")
                if d.get("run_id") != run:
                    raise ValueError("foreign_run")
                validate(d, self.base, self.plans, second, self.seen)
            except (ValueError, TypeError, KeyError, OverflowError) as exc:
                self.errors.append(dict(second=second, partition=msg.partition(), offset=msg.offset(),
                                        error=str(exc), received_at_utc=received))
                continue
            j = d["junction_id"]
            waiting.remove(j)
            self.seen.add(d["decision_id"])
            row = dict(d, received_at_utc=received, accepted_at_utc=utc(), actual_plan=self.plans[j],
                       status="kept", verified=False)
            # Kaynak ve kabul aynı süreçte. NTP düzeltmeleri bu süreyi etkilemez.
            row["monotonic_ms"] = (time.monotonic_ns()-self.stream.sent_at[j])/1e6
            self.rows.append(row)
            self.stream.feedback[j] = row
            if j in self.pending:
                self.pending.pop(j)["status"] = "superseded"
            if second == self.base["total_steps"]:
                row["status"] = "final"
            elif d["requested_plan"] != self.plans[j]:
                row["status"] = "pending"
                self.pending[j] = row

    def step(self, second):
        for j, signal in self.signals.items():
            if (j in self.pending and second < self.base["total_steps"] and
                    second-self.last[j] >= CFG["min_interval_s"] and
                    traci.trafficlight.getPhase(signal)==0 and traci.trafficlight.getSpentDuration(signal)==1):
                row = self.pending.pop(j)
                row["status"] = "failed"
                row.update(switch(signal,row["requested_plan"]))
                row.update(status="applied", applied_s=second,
                           safe_wait_s=second-row["source_window_end_s"])
                self.plans[j] = row["actual_plan"]
                self.last[j] = second
            self.active[j][self.plans[j]] += 1

    def finish(self, error):
        self.client.close()
        for row in self.pending.values():
            row["status"] = "cancelled"
        elapsed = time.monotonic()-self.start
        changes = Counter()
        timings = []
        for r in self.rows:
            last = r["last_produced_at_utc"]
            t = dict(decision_id=r["decision_id"], status=r["status"],
                     processing_ms=ms(r["processed_at_utc"],last),
                     decision_ms=ms(r["decision_at_utc"],r["processed_at_utc"]),
                     delivery_ms=ms(r["received_at_utc"],r["decision_at_utc"]),
                     total_ms=ms(r["accepted_at_utc"],last),
                     from_first_ms=ms(r["accepted_at_utc"],r["first_produced_at_utc"]))
            t["monotonic_ms"] = r["monotonic_ms"]
            t["clock_warning"] = t["delivery_ms"] < 0 or t["processing_ms"] < 0
            if r["verified"]:
                changes[r["junction_id"]] += 1
                t.update(application_ms=ms(r["applied_at_utc"],last),
                         verification_ms=ms(r["verified_at_utc"],r["applied_at_utc"]),
                         verified_total_ms=ms(r["verified_at_utc"],last), safe_wait_s=r["safe_wait_s"])
            timings.append(t)
        save(self.folder,"decisions.csv",self.rows)
        save(self.folder,"control_actions.csv",[r for r in self.rows if r["requested_plan"] != r["current_plan"]])
        save(self.folder,"latency.csv",timings)
        save(self.folder,"rejected.csv",self.errors)
        summary = dict(success=error is None,error=error,decisions=len(self.rows),
            requests=sum(r["requested_plan"]!=r["current_plan"] for r in self.rows),
            changes=sum(changes.values()), by_junction={j:changes[j] for j in self.signals},
            rejected=len(self.errors), timeouts=self.timeouts, fail_safe=int(error is not None),
            active_s=self.active, elapsed_s=elapsed, windows_per_s=len(self.rows)/elapsed,
            unique_per_s=sum(r["source_window_end_s"]-r["source_window_start_s"] for r in self.rows)/elapsed)
        foreign = sum(r["error"] == "foreign_run" for r in self.errors)
        summary.update(foreign=foreign, invalid=len(self.errors)-foreign)
        self.stream.control_stats = {k:summary[k] for k in
            ("timeouts","fail_safe","foreign","invalid","decisions","changes","elapsed_s")}
        summary['negative_delivery_count'] = sum(t['delivery_ms'] < 0 for t in timings)
        for group, applied in (("applied",True),("unchanged",False)):
            subset = [t for t in timings if (t["status"]=="applied")==applied]
            summary[group] = {k:stats(t[k] for t in subset) for k in (subset[0] if subset else {})
                              if k.endswith(("_ms","_s"))}
        (self.folder/"control.json").write_text(json.dumps(summary,indent=2),encoding="utf8")
