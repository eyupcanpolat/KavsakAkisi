"""JSON talebini sabit kalkış listesine dönüştürür."""
import json
import random
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def validate_demand(demand, definitions):
    seconds = demand.get("demand_seconds")
    clearance = demand.get("clearance_seconds")
    if type(seconds) is not int or seconds <= 0 or type(clearance) is not int or clearance < 0:
        raise ValueError("Talep süresi pozitif, boşalma süresi negatif olmayan tam sayı olmalı.")
    if "incident" in demand:
        event = demand["incident"]
        if not isinstance(event, dict) or event.get("type") != "lane_closure":
            raise ValueError("Geçersiz olay türü.")
        if not isinstance(event.get("lane"), str) or not event["lane"].strip():
            raise ValueError("Olay için şerit kimliği gerekli.")
        start, end = event.get("start"), event.get("end")
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= seconds:
            raise ValueError("Olay aralığı talep süresi içinde olmalı.")
    rates = demand.get("vehicles_per_hour")
    if not isinstance(rates, dict) or not rates:
        raise ValueError("Temel talep eksik.")
    for name, rate in rates.items():
        if name not in definitions or type(rate) not in (int, float) or not 0 <= rate <= 3600:
            raise ValueError(f"Geçersiz rota veya saatlik talep: {name}, {rate}")
    periods = demand.get("increases", [])
    if not isinstance(periods, list):
        raise ValueError("Talep artışları liste olmalı.")
    previous_end = 0
    for period in periods:
        if not isinstance(period, dict):
            raise ValueError("Geçersiz talep aralığı.")
        start, end = period.get("start"), period.get("end")
        if type(start) is not int or type(end) is not int or not previous_end <= start < end <= seconds:
            raise ValueError("Talep aralıkları sıralı, çakışmasız ve talep süresi içinde olmalı.")
        previous_end = end
        targets = period.get("vehicles_per_hour")
        if not isinstance(targets, dict) or not targets:
            raise ValueError("Artış için hedef talep eksik.")
        for name, target in targets.items():
            if name not in rates or type(target) not in (int, float) or not rates[name] < target <= 3600:
                raise ValueError(f"Geçersiz talep artışı: {name}, {target}")


def extra_departures(demand, seed, occupied):
    for period in demand.get("increases", []):
        start, end = period["start"], period["end"]
        for name, target in period["vehicles_per_hour"].items():
            increase = target - demand["vehicles_per_hour"][name]
            count = round(increase * (end - start) / 3600)
            available = [s for s in range(start, end) if (s, name) not in occupied]
            if count > len(available):
                raise ValueError(f"{name}: ek araçlar için yeterli boş kalkış saniyesi yok.")
            rng = random.Random(f"{seed}:{name}:{start}:{end}")
            for second in rng.sample(available, count):
                yield second, name, f"extra.{name}.{second}"


def generate_routes(source, demand, seed, destination):
    routes = ET.Element("routes")
    definitions = {r.attrib["id"]: r for r in ET.parse(source).findall("route")}
    validate_demand(demand, definitions)
    rng = random.Random(seed)
    departures = []
    seconds = demand["demand_seconds"]
    for name, rate in demand["vehicles_per_hour"].items():
        routes.append(definitions[name])
        count = round(rate * seconds / 3600)
        for second in rng.sample(range(seconds), count):
            departures.append((second, name))

    # Temel araçların kimlikleri ek kalkışlardan etkilenmemeli.
    vehicles = [(s, name, f"{name}.{i}") for i, (s, name) in enumerate(sorted(departures))]
    vehicles.extend(extra_departures(demand, seed, set(departures)))
    for second, name, vehicle_id in sorted(vehicles):
        ET.SubElement(routes, "vehicle", id=vehicle_id, route=name,
                      depart=str(second), departLane="best")
    ET.indent(routes)
    with destination.open("xb") as file:
        ET.ElementTree(routes).write(file, encoding="utf-8", xml_declaration=True)
    return len(vehicles)


def new_folder(parent):
    parent.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="run_", dir=parent))


def replay(previous):
    settings = json.loads((previous / "config.json").read_text(encoding="utf-8"))
    folder = new_folder(previous.parent)
    for name in ("routes.rou.xml", "config.json"):
        shutil.copyfile(previous / name, folder / name)
    return settings, folder


def prepare_scenario(base, scenario, outputs):
    demand = json.loads(scenario.read_text(encoding="utf-8"))
    seed = base["seed"]
    folder = new_folder(outputs / scenario.stem / f"seed_{seed}")
    source = Path(__file__).resolve().parent / base["routes"]
    count = generate_routes(source, demand, seed, folder / "routes.rou.xml")
    settings = dict(base, seed=seed, routes="routes.rou.xml",
                    seconds=demand["demand_seconds"] + demand["clearance_seconds"])
    settings["demand"] = demand
    settings["planned"] = count
    (folder / "config.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
    return settings, folder
