"""Simülasyon zamanında [başlangıç, bitiş) aralıkları ve yaklaşım ölçümleri."""
import json
import math
from collections import defaultdict
from datetime import datetime

from streaming.schemas import CONFIG, utc


def bounds(step, total, size):
    start = (step - 1) // size * size
    return start, min(start + size, total)


def number(x):
    return type(x) in (int, float) and math.isfinite(x) and x >= 0


def check_values(row):
    cars, stopped = row["vehicle_count"], row["halted_count"]
    if type(cars) != int or type(stopped) != int or not 0 <= stopped <= cars:
        raise ValueError("Araç veya duruş sayısı geçersiz")
    speed = row["mean_speed_m_s"]
    if (cars and not number(speed)) or (not cars and speed is not None):
        raise ValueError("Hız geçersiz")
    if not number(row["waiting_time_s"]) or not number(row["occupancy_pct"]) or row["occupancy_pct"] > 100:
        raise ValueError("Bekleme veya doluluk geçersiz")


def validate(row):
    if not isinstance(row, dict) or row.get("schema_version") != 1:
        raise ValueError("Şema sürümü geçersiz")
    for name in ("run_id", "scenario", "control_method", "signal_id", "current_plan", "phase_state"):
        if not isinstance(row.get(name), str) or not row[name].strip():
            raise ValueError(f"Eksik alan: {name}")
    if ":" in row["run_id"] or len(row["run_id"]) > 128:
        raise ValueError("Koşu kimliği geçersiz")
    step, total = row["simulation_step"], row["total_steps"]
    if any(type(row[k]) != int for k in ("simulation_step", "total_steps", "seed", "current_phase")):
        raise ValueError("Tam sayı alanı geçersiz")
    if not 1 <= step <= total or row["simulation_time_s"] != step or row["current_phase"] < 0:
        raise ValueError("Simülasyon zamanı veya faz geçersiz")
    j = row["junction_id"]
    if j not in CONFIG["approaches"] or type(row["incident_active"]) != bool:
        raise ValueError("Kavşak veya olay durumu geçersiz")
    if row["event_id"] != f"{row['run_id']}:{j}:{step}":
        raise ValueError("Olay kimliği geçersiz")
    if datetime.fromisoformat(row["produced_at_utc"]).utcoffset() is None:
        raise ValueError("UTC zaman damgası eksik")
    check_values(row)
    lanes = row["lanes"]
    if not isinstance(lanes, list) or not lanes or len({l["lane_id"] for l in lanes}) != len(lanes):
        raise ValueError("Şerit eksik veya yinelenmiş")
    for lane in lanes:
        check_values(lane)
        edge = lane["edge_id"]
        if (not number(lane["length_m"]) or not lane["length_m"]
                or lane["lane_id"].rsplit("_", 1)[0] != edge
                or CONFIG["approaches"][j][edge] != lane["approach_id"]):
            raise ValueError("Şerit veya yaklaşım geçersiz")
    for field in ("vehicle_count", "halted_count", "waiting_time_s"):
        if not math.isclose(sum(l[field] for l in lanes), row[field]):
            raise ValueError(f"Şerit toplamı tutarsız: {field}")
    expected = snapshot(lanes)
    for field in ("mean_speed_m_s", "occupancy_pct"):
        if row[field] != expected[field] and not math.isclose(row[field], expected[field], abs_tol=1e-8):
            raise ValueError(f"Şerit ortalaması tutarsız: {field}")


def snapshot(lanes):
    cars = sum(l["vehicle_count"] for l in lanes)
    length = sum(l["length_m"] for l in lanes)
    return dict(vehicle_count=cars, halted_count=sum(l["halted_count"] for l in lanes),
                waiting_time_s=sum(l["waiting_time_s"] for l in lanes),
                occupancy_pct=sum(l["length_m"]*l["occupancy_pct"] for l in lanes)/length,
                mean_speed_m_s=sum(l["vehicle_count"]*(l["mean_speed_m_s"] or 0) for l in lanes)/cars
                if cars else None)


def indicators(rows):
    n = len(rows)
    cars = sum(r["vehicle_count"] for r in rows)
    waiting = sum(r["waiting_time_s"] for r in rows)
    speed = sum(r["vehicle_count"] * (r["mean_speed_m_s"] or 0) for r in rows)
    return dict(sample_count=n, mean_queue=sum(r["halted_count"] for r in rows)/n,
                max_queue=max(r["halted_count"] for r in rows), mean_waiting=waiting/n,
                mean_waiting_per_vehicle=waiting/cars if cars else None,
                mean_speed=speed/cars if cars else None,
                mean_occupancy=sum(r["occupancy_pct"] for r in rows)/n, mean_vehicles=cars/n)


def aggregate(payloads):
    rows = [json.loads(p) for p in payloads]
    first = rows[0]
    start, end = bounds(first["simulation_step"], first["total_steps"], CONFIG["window_seconds"])
    result = {k: first[k] for k in ("schema_version", "run_id", "scenario", "seed",
                                    "control_method", "junction_id", "signal_id")}
    approaches = defaultdict(list)
    for row in rows:
        groups = defaultdict(list)
        for lane in row["lanes"]:
            groups[lane["approach_id"]].append(lane)
        for name, lanes in groups.items():
            approaches[name].append(snapshot(lanes))
    return result | indicators(rows) | dict(
        metric_id=f"{first['run_id']}:{first['junction_id']}:{start}:{end}",
        window_start_s=start, window_end_s=end,
        approaches={k: indicators(v) for k, v in approaches.items()},
        incident_active=any(r["incident_active"] for r in rows),
        first_produced_at_utc=first["produced_at_utc"], last_produced_at_utc=rows[-1]["produced_at_utc"],
        processed_at_utc=utc())
