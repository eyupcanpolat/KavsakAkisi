"""Üç bağlantılı kavşakta sabit sinyal planı ve TraCI ölçümü."""
import argparse
import csv
import json
import os
from pathlib import Path

import sumo
import traci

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


def observe(config, output):
    signals = config["signals"]
    lanes = {}
    for name, signal in signals.items():
        start_fixed(signal)
        lanes[name] = incoming_lanes(signal)
        if not lanes[name]:
            raise ValueError(f"{name}: otomobil şeridi bulunamadı.")

    arrived = 0
    trace = {}
    with output.open("w", newline="", encoding="utf-8") as file:
        rows = csv.writer(file)
        rows.writerow(["time_s", "junction", "plan", "phase", "vehicles", "halted"])
        for _ in range(config["seconds"]):
            traci.simulationStep()
            second = int(traci.simulation.getTime())
            arrived += traci.simulation.getArrivedNumber()
            queues = []
            for name, signal in signals.items():
                cars = [car for lane in lanes[name] for car in traci.lane.getLastStepVehicleIDs(lane)]
                if "izci" in cars:
                    trace.setdefault(name, second)
                halted = sum(traci.lane.getLastStepHaltingNumber(lane) for lane in lanes[name])
                plan = traci.trafficlight.getProgram(signal)
                phase = traci.trafficlight.getPhase(signal)
                rows.writerow([second, name, plan, phase, len(cars), halted])
                queues.append(f"{name}: {halted}")
            if second % config["print_every"] == 0:
                print(f"{second:3d} sn | Duran araçlar | " + " | ".join(queues))
    return trace, arrived


def run(config, folder, gui=False):
    folder.mkdir(parents=True, exist_ok=True)
    binary = "sumo-gui" if gui else "sumo"
    if os.name == "nt":
        binary += ".exe"
    command = [
        str(SUMO_DIR / "bin" / binary),
        "--net-file", str(SUMO_DIR / config["network"]),
        "--route-files", str(ROOT / config["routes"]),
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
        return observe(config, folder / "junctions.csv")
    finally:
        traci.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gui", action="store_true", help="SUMO penceresini göster")
    args = parser.parse_args()
    settings = json.loads((ROOT / "config/pilot.json").read_text(encoding="utf-8"))
    visits, total = run(settings, ROOT / "outputs", args.gui)
    print("İzci, giriş şeritlerinde ilk kez:", " -> ".join(f"{k} ({v} sn)" for k, v in visits.items()))
    print(f"Varış sayısı: {total} | Çıktılar: outputs/junctions.csv ve outputs/trips.xml")
