"""Üç bağlantılı kavşakta sabit sinyal planı ve TraCI ölçümü."""
import argparse
import csv
import json
import os
import statistics
import xml.etree.ElementTree as ET
from pathlib import Path

import sumo
import traci
from traci import constants as tc

from scenario import prepare_scenario, replay
from incident import LaneClosure

ROOT = Path(__file__).resolve().parent
SUMO_DIR = Path(sumo.SUMO_HOME)
FIXED = "fixed"


def start_fixed(signal):
    """Ağdaki faz sırasını ve sarı geçişleri koru, süreleri sabitle."""
    tl = traci.trafficlight
    active = tl.getProgram(signal)
    program = next(p for p in tl.getAllProgramLogics(signal) if p.programID == active)
    phases = [tl.Phase(p.duration, p.state) for p in program.phases]
    fixed = tl.Logic(FIXED, traci.constants.TRAFFICLIGHT_TYPE_STATIC, 0, phases)
    tl.setProgramLogic(signal, fixed)
    tl.setProgram(signal, FIXED)
    if tl.getProgram(signal) != FIXED:
        raise RuntimeError(f"Sabit plan etkinleşmedi: {signal}")


def incoming_lanes(signal):
    # Bir şerit, farklı dönüş hareketleri için birkaç kez listelenebilir.
    lanes = set(traci.trafficlight.getControlledLanes(signal))
    return sorted(lane for lane in lanes if "passenger" not in traci.lane.getDisallowed(lane))


def measure(lanes):
    cars = []
    halted = waiting = speed_sum = occupancy_sum = 0
    for lane, length in lanes.items():
        data = traci.lane.getSubscriptionResults(lane)
        ids = data[tc.LAST_STEP_VEHICLE_ID_LIST]
        cars.extend(ids)
        halted += data[tc.LAST_STEP_VEHICLE_HALTING_NUMBER]
        waiting += data[tc.VAR_WAITING_TIME]
        speed_sum += len(ids) * data[tc.LAST_STEP_MEAN_SPEED]
        occupancy_sum += length * data[tc.LAST_STEP_OCCUPANCY]
    speed = speed_sum / len(cars) if cars else None
    return cars, halted, speed, waiting, 100 * occupancy_sum / sum(lanes.values())


def record_lanes(writer, second, junction, lanes, previous):
    for lane in lanes:
        current = set(traci.lane.getSubscriptionResults(lane)[tc.LAST_STEP_VEHICLE_ID_LIST])
        entered = current - previous.get(lane, set())
        writer.writerow([second, junction, lane, len(current), len(entered), " ".join(sorted(entered))])
        previous[lane] = current


def observe(config, output, gui=False):
    signals = config["signals"]
    lanes = {}
    for name, signal in signals.items():
        start_fixed(signal)
        lanes[name] = {lane: traci.lane.getLength(lane) for lane in incoming_lanes(signal)}
        for lane in lanes[name]:
            traci.lane.subscribe(lane, [
                tc.LAST_STEP_VEHICLE_ID_LIST, tc.LAST_STEP_VEHICLE_HALTING_NUMBER,
                tc.LAST_STEP_MEAN_SPEED, tc.VAR_WAITING_TIME, tc.LAST_STEP_OCCUPANCY,
            ])
        if not lanes[name]:
            raise ValueError(f"{name}: otomobil şeridi bulunamadı.")

    event = config.get("demand", {}).get("incident")
    closure = LaneClosure(event, output.parent, gui) if event else None
    arrived = departed = teleports = 0
    trace = {}
    previous = {}
    with (
        output.open("w", newline="", encoding="utf-8") as file,
        (output.parent / "lanes.csv").open("w", newline="", encoding="utf-8") as lane_file,
    ):
        lane_rows = csv.writer(lane_file)
        lane_rows.writerow(["time_s", "junction", "lane", "vehicles", "entries", "entered_ids"])
        rows = csv.writer(file)
        rows.writerow(["time_s", "junction", "plan", "phase", "vehicles", "halted",
                       "signal_id", "mean_speed_m_s", "waiting_s", "occupancy_pct"])
        for step in range(config["seconds"]):
            if closure:
                closure.update(step)
            traci.simulationStep()
            second = int(traci.simulation.getTime())
            arrived += traci.simulation.getArrivedNumber()
            departed += traci.simulation.getDepartedNumber()
            teleports += traci.simulation.getStartingTeleportNumber()
            queues = []
            for name, signal in signals.items():
                record_lanes(lane_rows, second, name, lanes[name], previous)
                cars, halted, speed, waiting, occupancy = measure(lanes[name])
                if "izci" in cars:
                    trace.setdefault(name, second)
                plan = traci.trafficlight.getProgram(signal)
                phase = traci.trafficlight.getPhase(signal)
                rows.writerow([second, name, plan, phase, len(cars), halted,
                               signal, speed, waiting, occupancy])
                queues.append(f"{name}: {halted}")
            if second % config["print_every"] == 0:
                print(f"{second:3d} sn | Duran araçlar | " + " | ".join(queues))
    if closure and closure.active:
        closure.update(config["seconds"])
    return trace, arrived, departed, teleports


def save_summary(folder, planned, arrived, departed, teleports):
    trips = ET.parse(folder / "trips.xml").findall("tripinfo")
    finished = [t for t in trips if float(t.get("arrival")) >= 0]
    delays = [float(t.get("departDelay")) for t in trips if float(t.get("depart")) >= 0]
    if len(finished) != arrived or len(delays) != departed:
        raise RuntimeError("TraCI ve tripinfo araç sayıları uyuşmuyor.")
    summary = {
        "planned": planned, "departed": departed, "arrived": arrived,
        "not_departed": planned - departed, "incomplete_after_departure": departed - arrived,
        "unfinished": planned - arrived, "teleports": teleports,
        "delayed": sum(d > 0 for d in delays),
        "mean_depart_delay_s": statistics.mean(delays) if delays else None,
        "max_depart_delay_s": max(delays, default=None),
        "last_arrival_s": max((float(t.get("arrival")) for t in finished), default=None),
        "mean_waiting_s": statistics.mean(float(t.get("waitingTime")) for t in finished) if finished else None,
        "mean_duration_s": statistics.mean(float(t.get("duration")) for t in finished) if finished else None,
    }
    (folder / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def run(config, folder, gui=False):
    folder.mkdir(parents=True, exist_ok=True)
    binary = "sumo-gui" if gui else "sumo"
    if os.name == "nt":
        binary += ".exe"
    routes = (folder if "demand" in config else ROOT) / config["routes"]
    command = [
        str(SUMO_DIR / "bin" / binary),
        "--net-file", str(SUMO_DIR / config["network"]),
        "--route-files", str(routes),
        "--seed", str(config["seed"]), "--step-length", "1",
        "--tripinfo-output", str(folder / "trips.xml"),
        "--tripinfo-output.write-unfinished", "--no-step-log",
    ]
    if gui:
        command += ["--start", "--delay", "100", "--quit-on-end"]
    traci.start(command)
    try:
        if gui:
            view = traci.gui.getIDList()[0]
            traci.gui.setBoundary(view, *config["view_bounds"])
        trace, arrived, departed, teleports = observe(config, folder / "junctions.csv", gui)
    finally:
        traci.close()
    if "planned" in config:
        save_summary(folder, config["planned"], arrived, departed, teleports)
    return trace, arrived


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gui", action="store_true", help="SUMO penceresini göster")
    scenarios = {p.stem: p for p in (ROOT / "config/scenarios").glob("*.json")}
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--scenario", choices=sorted(scenarios))
    mode.add_argument("--replay", type=Path, help="Önceki deney klasörünü yeniden çalıştır")
    parser.add_argument("--seed", type=int, help="Rastgele tohum")
    args = parser.parse_args()
    settings = json.loads((ROOT / "config/pilot.json").read_text(encoding="utf-8"))
    folder = ROOT / "outputs"
    if args.seed is not None:
        if args.replay:
            parser.error("--replay kayıtlı tohumu kullanır.")
        if not 0 <= args.seed <= 2147483647:
            parser.error("Tohum 0 ile 2147483647 arasında olmalı.")
        settings["seed"] = args.seed
    if args.scenario:
        settings, folder = prepare_scenario(settings, scenarios[args.scenario], folder)
    elif args.replay:
        settings, folder = replay(args.replay)
    visits, total = run(settings, folder, args.gui)
    if args.scenario or args.replay:
        summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        print(f"Planlanan: {summary['planned']} | Giren: {summary['departed']} | "
              f"Giremeyen: {summary['not_departed']} | Girip varamayan: {summary['incomplete_after_departure']} | "
              f"Teleport: {summary['teleports']} | En uzun kalkış gecikmesi (sn): {summary['max_depart_delay_s']}")
    else:
        print("İzci, giriş şeritlerinde ilk kez:", " -> ".join(f"{k} ({v} sn)" for k, v in visits.items()))
    print(f"Varış sayısı: {total} | Çıktılar: {folder}")
