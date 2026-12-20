"""JSON talebini sabit kalkış listesine dönüştürür."""
import json
import random
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def generate_routes(source, demand, seed, destination):
    routes = ET.Element("routes")
    definitions = {r.attrib["id"]: r for r in ET.parse(source).findall("route")}
    rng = random.Random(seed)
    departures = []
    seconds = demand["demand_seconds"]
    for name, rate in demand["vehicles_per_hour"].items():
        if name not in definitions or not 0 < rate <= 3600:
            raise ValueError(f"Geçersiz rota veya saatlik talep: {name}, {rate}")
        routes.append(definitions[name])
        count = round(rate * seconds / 3600)
        for second in rng.sample(range(seconds), count):
            departures.append((second, name))

    for index, (second, name) in enumerate(sorted(departures)):
        ET.SubElement(routes, "vehicle", id=f"{name}.{index}", route=name,
                      depart=str(second), departLane="best")
    ET.indent(routes)
    with destination.open("xb") as file:
        ET.ElementTree(routes).write(file, encoding="utf-8", xml_declaration=True)
    return len(departures)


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
