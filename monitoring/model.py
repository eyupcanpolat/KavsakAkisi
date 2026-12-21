"""Kafka ve arşiv için ortak kimlikler, birimler ve zaman eksenleri."""
import math
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from control.signal_plans import PLANS
from control.threshold import level, pressure, valid
from streaming.schemas import CONFIG, encode
from streaming.windows import validate


def post(sql, data=b""):
    request = Request("http://clickhouse:8123/?wait_end_of_query=1",
                      data=sql.encode()+b"\n"+data, headers={"X-ClickHouse-User":"collector"})
    try:
        with urlopen(request, timeout=30) as response:
            return response.read().decode()
    except HTTPError as error:
        raise RuntimeError(error.read(700).decode(errors="replace")) from error


def insert(rows):
    if rows:
        post("INSERT INTO traffic.records FORMAT JSONEachRow", b"\n".join(map(encode,rows)))


def timestamp(value):
    date = datetime.fromisoformat(value)
    if date.utcoffset() is None:
        raise ValueError("UTC")
    return round(date.timestamp()*1000)


def delta(end,start):
    return (datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()*1000


def direction(j, phase):
    groups = {"K1":["Ana yol","Raylı geçiş","Newton / Leibniz"],
              "K2":["Raylı geçiş","Ana yol · ileri","Damm","Ana yol · ters"],
              "K3":["Ana yol","Raylı geçiş","Studio"]}
    name = groups[j][phase//3]
    return "Sarı geçiş" if phase%3==2 else name


def require(condition):
    if not condition:
        raise ValueError("Eksik veya tutarsız kayıt")


def record(kind, m, key, second, at, **extra):
    require(type(second) is int and 0 <= second <= 4294967295)
    require(m["schema_version"]==1 and type(m["seed"]) is int and 0<=m["seed"]<=2147483647)
    require(all(isinstance(m[k],str) and m[k].strip() for k in ("run_id","scenario","control_method")))
    require(":" not in m["run_id"] and len(m["run_id"])<=128)
    return dict(kind=kind, run_id=m["run_id"], seed=m["seed"], scenario=m["scenario"],
                controller=m["control_method"], junction_id=m.get("junction_id",""), id=key,
                sim_s=second, at_ms=timestamp(at), payload=encode(m).decode(),
                origin="kafka",version=2,**extra)


def decision(m):
    start,end = m["source_window_start_s"],m["source_window_end_s"]
    require(type(start) is int and 0<=start<end<=start+CONFIG["window_seconds"])
    metric = f"{m['run_id']}:{m['junction_id']}:{start}:{end}"
    require(m["junction_id"] in CONFIG["approaches"] and m["source_metric_id"]==metric
            and m["decision_id"]==metric+":threshold" and m["control_method"]=="threshold"
            and m["current_plan"] in PLANS and m["requested_plan"] in PLANS and m["reason"]
            and m["traffic_level"] in ("LOW","MEDIUM","HIGH")
            and m["decision_type"] in ("KEEP_CURRENT","WAIT_MIN_INTERVAL","WAIT_HYSTERESIS",
                                       "CHANGE_PLAN","PREVENT_STARVATION"))
    return record("control",m,m["decision_id"],end,m["decision_at_utc"],
                  plan=m["requested_plan"],level=m["traffic_level"])


def feedback(m):
    decision(m)
    end = m["source_window_end_s"]
    delivery = delta(m["received_at_utc"],m["decision_at_utc"])
    processing = delta(m["processed_at_utc"],m["last_produced_at_utc"])
    elapsed = m.get("monotonic_ms")
    quality = "monotonic" if elapsed is not None else "same_host_utc"
    if elapsed is None:
        elapsed = delta(m["accepted_at_utc"],m["last_produced_at_utc"])
    require(math.isfinite(elapsed))
    yield record("receipt",m,m["decision_id"],end,m["accepted_at_utc"],total_ms=elapsed,
                 quality=quality,delivery_ms=delivery,processing_ms=processing)
    if m["status"]=="applied":
        require(m["verified"] is True and m["phase"]==0 and m["applied_s"]>end
                and m["actual_plan"]==m["requested_plan"]!=m["current_plan"])
        yield record("action",m,m["decision_id"],m["applied_s"],m["verified_at_utc"],
                     plan=m["actual_plan"],phase=m["phase"])


def transform(kind,m):
    if kind=="dlq":
        require(m["reason"] and m["source"])
        key = f"{m['source']}:{m['partition']}:{m['offset']}"
        yield dict(kind="duplicate" if m["reason"]=="duplicate event_id" else "dlq",
                   id=key,at_ms=timestamp(m["processed_at_utc"]),origin="kafka",version=2,
                   payload=encode(m).decode())
        return
    if kind=="control":
        yield decision(m)
        return
    if kind=="metrics":
        require(valid(m))
        scores = [pressure(a) for k,a in m["approaches"].items() if k!="main_reverse_exit"]
        for k in ("mean_queue","mean_occupancy","mean_vehicles","mean_speed","mean_waiting_per_vehicle"):
            require((m[k] is None and not m["mean_vehicles"] and k in ("mean_speed","mean_waiting_per_vehicle"))
                    or 0<=m[k]<math.inf)
        yield record(kind,m,m["metric_id"],m["window_end_s"],m["processed_at_utc"],
                     processing_ms=delta(m["processed_at_utc"],m["last_produced_at_utc"]),
                     level=level(max(scores)),queue=m["mean_queue"],speed=m["mean_speed"],
                     waiting=m["mean_waiting_per_vehicle"],vehicles=m["mean_vehicles"],
                     occupancy=m["mean_occupancy"],plan=m["current_plan"])
        return
    if kind=="raw":
        validate(m)
        j = m["junction_id"]
        require(m["current_plan"] in PLANS and m["current_phase"]>=0)
        second = m["simulation_step"]
        yield record(kind,m,m["event_id"],second,m["produced_at_utc"],plan=m["current_plan"],
                     phase=m["current_phase"],direction=direction(j,m["current_phase"]),
                     vehicles=m["vehicle_count"],queue=m["halted_count"],speed=m["mean_speed_m_s"],
                     waiting=m["waiting_time_s"]/m["vehicle_count"] if m["vehicle_count"] else None,
                     occupancy=m["occupancy_pct"])
        reports = [m["feedback"]] if "feedback" in m else []
    else:
        second = m["simulation_time_s"]
        require(m["event_type"] in ("run_start","lane_closed","lane_opened","run_end")
                and type(m["success"]) is bool
                and m["event_id"]==f"{m['run_id']}:{m['event_type']}:{second}")
        yield record(kind,m,m["event_id"],second,m["event_timestamp_utc"])
        reports = m.get("feedback",[])
    for item in reports:
        require(all(m[k]==item[k] for k in ("run_id","scenario","seed","control_method")))
        if kind=="raw":
            require(item["junction_id"]==j and item["actual_plan"]==m["current_plan"])
        yield from feedback(item)
