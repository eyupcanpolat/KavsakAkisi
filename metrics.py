"""SUMO yolculukları, araç hareketleri ve kavşak ölçümleri."""
import csv
import math
import json
import statistics as st
import xml.etree.ElementTree as ET
from collections import defaultdict


def mean(values):
    return st.mean(values) if values else None


def throughput(arrivals, start, end):
    if end <= start:
        raise ValueError("Geçersiz ölçüm aralığı.")
    count = sum(start <= t < end for t in arrivals)
    rate = count / (end - start)
    return {"arrivals": count, "veh_s": rate, "veh_h": 3600 * rate}


def junction_metrics(rows):
    vehicles = sum(int(r["vehicles"]) for r in rows)
    weighted = sum(int(r["vehicles"]) * float(r["mean_speed_m_s"] or 0) for r in rows)
    queue = [int(r["halted"]) for r in rows]
    return {
        "mean_queue_vehicles": st.mean(queue),
        "max_queue_vehicles": max(queue),
        "mean_speed_m_s": weighted / vehicles if vehicles else None,
        "mean_occupancy_pct": st.mean(float(r["occupancy_pct"]) for r in rows),
        "mean_snapshot_waiting_s": st.mean(float(r["waiting_s"]) for r in rows),
    }


def read_junctions(folder):
    with (folder / "junctions.csv").open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def stop_count(speeds):
    moving = False
    count = 0
    for speed in speeds:
        if speed >= 0.2:
            moving = True
        elif speed <= 0.1 and moving:
            count += 1
            moving = False
    return count


def co2_metrics(mg, vehicles, distance_m):
    grams = mg / 1000
    return {"co2_total_g": grams, "co2_total_kg": grams / 1000,
            "co2_per_vehicle_g": grams / vehicles if vehicles else None,
            "co2_g_km": mg / distance_m if distance_m else None}


def vehicle_metrics(folder, trips):
    speeds = defaultdict(list)
    models = set()
    for _, step in ET.iterparse(folder / "emissions.xml"):
        if step.tag != "timestep":
            continue
        for car in step:
            speeds[car.attrib["id"]].append(float(car.attrib["speed"]))
            models.add(car.attrib["eclass"])
        step.clear()

    total = different = 0
    with (folder / "stops.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["vehicle", "stops", "waitingCount"])
        for trip in trips:
            name = trip.attrib["id"]
            samples = speeds[name]
            if not samples:
                raise ValueError(f"Hız örneği eksik: {name}")
            if float(trip.get("arrival")) >= 0:
                # SUMO varış anında aracı saniyelik çıktıdan kaldırır.
                samples.append(float(trip.get("arrivalSpeed")))
            stops = stop_count(samples)
            episodes = int(trip.get("waitingCount"))
            writer.writerow([name, stops, episodes])
            different += stops != episodes
            total += stops
    result = {"total_stops": total, "stops_per_vehicle": total / len(trips) if trips else None,
              "waiting_count": sum(int(t.get("waitingCount")) for t in trips),
              "stop_mismatches": different, "emission_class": ", ".join(sorted(models))}
    # Cihaz, varış hareketi dahil adım sürelerini zaten hesaba katar.
    mg = sum(float(t.find("emissions").attrib["CO2_abs"]) for t in trips)
    distance = sum(float(t.get("routeLength")) for t in trips)
    return result | co2_metrics(mg, len(trips), distance)


def save_summary(folder, config, arrived, departed, teleports):
    planned = config["planned"]
    trips = [t for t in ET.parse(folder / "trips.xml").findall("tripinfo")
             if float(t.get("depart")) >= 0]
    finished = [t for t in trips if float(t.get("arrival")) >= 0]
    arrivals = [float(t.get("arrival")) for t in finished]
    delays = [float(t.get("departDelay")) for t in trips]
    if len(finished) != arrived or len(trips) != departed or len({t.get("id") for t in trips}) != departed:
        raise RuntimeError("TraCI ve tripinfo araç sayıları uyuşmuyor.")
    summary = {
        "planned": planned, "departed": departed, "arrived": arrived,
        "not_departed": planned - departed, "incomplete_after_departure": departed - arrived,
        "unfinished": planned - arrived, "teleports": teleports,
        "completion_pct": 100 * arrived / planned if planned else None,
        "delayed": sum(d > 0 for d in delays),
        "mean_depart_delay_s": mean(delays), "max_depart_delay_s": max(delays, default=None),
        "last_arrival_s": max(arrivals, default=None),
        "mean_waiting_s": mean([float(t.get("waitingTime")) for t in finished]),
        "mean_duration_s": mean([float(t.get("duration")) for t in finished]),
        "mean_time_loss_s": mean([float(t.get("timeLoss")) for t in finished]),
    }
    by_route = {True:[],False:[]}
    for trip in finished:
        side = trip.get("id").removeprefix("extra.").split(".")[0] in {"newton","studio","damm"}
        by_route[side].append(float(trip.get("waitingTime")))
    waits = sorted(by_route[True]+by_route[False])
    summary.update(main_wait_s=mean(by_route[False]),side_wait_s=mean(by_route[True]),
                   p95_wait_s=waits[math.ceil(.95*len(waits))-1] if waits else None)
    active = config["demand"]["demand_seconds"]
    rows = read_junctions(folder)
    if len(rows) != config["seconds"] * len(config["signals"]):
        raise ValueError("Kavşak ölçümleri eksik.")
    summary.update(junction_metrics([r for r in rows if int(r["time_s"]) <= active]))
    summary.update(vehicle_metrics(folder, trips))
    for name, end in [("active", active), ("full", config["seconds"])]:
        for key, value in throughput(arrivals, 0, end).items():
            summary[f"{name}_{key}"] = value
    if summary["full_arrivals"] != arrived:
        raise ValueError("Varış zamanları simülasyon aralığı dışında.")
    (folder / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
