"""Üç bağlantılı kavşakta sabit sinyal planı ve TraCI ölçümü."""
import argparse
import csv
import json
import os
import math
import time
from contextlib import nullcontext
from pathlib import Path

import sumo
import traci
from traci import constants as tc

from scenario import prepare_scenario, replay
from incident import LaneClosure
from metrics import save_summary

ROOT = Path(__file__).resolve().parent
SUMO_DIR = Path(sumo.SUMO_HOME)
FIXED = "fixed"
LEARNED = ("madqn","qmix","mappo")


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


def observe(*args, **kwargs):
    return next(simulation(*args, **kwargs))


def simulation(config, output, gui=False, stream=None, rate=None, on_window=None, controller=None,
               learning=None, viewer=None):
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

    if controller:
        controller.setup()
    if learning:
        learning.setup(lanes)
    event = config.get("demand", {}).get("incident")
    closure = LaneClosure(event, output.parent, gui, stream) if event else None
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
        started = time.monotonic()
        for step in range(config["seconds"]):
            if closure:
                closure.update(step)
            traci.simulationStep()
            if learning and learning.fast:
                # Aynı simülasyon, yalnız eğitimde gereken abonelikler ve olaylar.
                second = step+1
                learning.apply(second)
                learning.sample(second)
                if second % 90 == 0 and second < config["seconds"]:
                    yield second
                continue
            second = int(traci.simulation.getTime())
            if controller:
                controller.step(second)
            if learning:
                learning.apply(second)
            arrived += traci.simulation.getArrivedNumber()
            departed += traci.simulation.getDepartedNumber()
            teleports += traci.simulation.getStartingTeleportNumber()
            queues = []
            junctions = {} if viewer else None
            for name, signal in signals.items():
                record_lanes(lane_rows, second, name, lanes[name], previous)
                cars, halted, speed, waiting, occupancy = measure(lanes[name])
                if "izci" in cars:
                    trace.setdefault(name, second)
                plan = traci.trafficlight.getProgram(signal)
                phase = traci.trafficlight.getPhase(signal)
                if viewer or stream:
                    state = traci.trafficlight.getRedYellowGreenState(signal)
                if viewer:
                    junctions[name] = dict(plan=plan, phase=phase, state=state, queue=halted)
                rows.writerow([second, name, plan, phase, len(cars), halted,
                               signal, speed, waiting, occupancy])
                if stream:
                    stream.publish(second, name, signal, plan, phase,
                                   state,
                                   (cars, halted, speed, waiting, occupancy), lanes[name],
                                   bool(closure and closure.active))
                queues.append(f"{name}: {halted}")
            if viewer:
                viewer.capture(second, junctions, closure.lane if closure and closure.active else None)
            if learning:
                learning.sample(second)
                if second % 90 == 0 and second < config["seconds"]:
                    yield second
            if stream and on_window:
                stream.window_boundary(second, on_window)
            if rate:
                time.sleep(max(0, started + second / rate - time.monotonic()))
            if second % config["print_every"] == 0:
                print(f"{second:3d} sn | Duran araçlar | " + " | ".join(queues))
    if closure and closure.active:
        closure.update(config["seconds"])
    yield None if learning and learning.fast else (trace, arrived, departed, teleports)


def sumo_command(config, folder, gui, rate):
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
    if "planned" in config:
        command += ["--device.emissions.probability", "1", "--emission-output",
                    str(folder / "emissions.xml"), "--emission-output.attributes", "speed,eclass,CO2",
                    "--emission-output.precision", "6"]
    if gui:
        command += ["--start", "--delay", "0" if rate else "100", "--quit-on-end"]
    return command


def run(config, folder, gui=False, *, kafka=False, scenario=None, rate=None, on_window=None, control=FIXED, model=None,
        viewer=None):
    if control in LEARNED:
        if kafka or on_window:
            raise ValueError("Öğrenilmiş politika doğrudan TraCI ile çalışır. Kafka seçeneğini kaldırın.")
        from rl.evaluate import evaluate
        return evaluate(config, folder, model, gui, rate, algorithm=control, viewer=viewer)
    if control not in (FIXED,"threshold"):
        raise ValueError(control)
    run_start = time.monotonic()
    kafka = kafka or control == "threshold"
    folder.mkdir(parents=True, exist_ok=True)
    traci.start(sumo_command(config, folder, gui, rate))
    try:
        if gui:
            view = traci.gui.getIDList()[0]
            traci.gui.setBoundary(view, *config["view_bounds"])
        connection = nullcontext()
        if kafka:
            from streaming.producer import session
            connection = session(folder, scenario or "pilot", dict(config, control_method=control))
        with connection as stream:
            controller = None
            if control == "threshold":
                from control.controller import Controller
                controller = Controller(stream, config["signals"], folder)
                on_window = controller.boundary
            error = None
            try:
                trace, arrived, departed, teleports = observe(
                    config, folder / "junctions.csv", gui, stream, rate, on_window, controller, viewer=viewer)
            except BaseException as exc:
                error = repr(exc)
                raise
            finally:
                if controller:
                    controller.finish(error)
    finally:
        traci.close()
    if "planned" in config:
        save_summary(folder, config, arrived, departed, teleports)
    if control == "threshold":
        path = folder / "control.json"
        summary = json.loads(path.read_text(encoding="utf8"))
        summary["run_elapsed_s"] = time.monotonic() - run_start
        path.write_text(json.dumps(summary,indent=2),encoding="utf8")
    return trace, arrived


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", choices=[FIXED,"threshold",*LEARNED], default=FIXED)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--gui", action="store_true", help="SUMO penceresini göster")
    parser.add_argument("--kafka", action="store_true", help="TraCI ölçümlerini Kafka'ya aktar")
    parser.add_argument("--speed", type=float, help="Gerçek saniyede hedef simülasyon saniyesi")
    scenarios = {p.stem: p for p in (ROOT / "config/scenarios").glob("*.json")}
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--scenario", choices=sorted(scenarios))
    mode.add_argument("--replay", type=Path, help="Önceki deney klasörünü yeniden çalıştır")
    parser.add_argument("--seed", type=int, help="Rastgele tohum")
    args = parser.parse_args()
    if args.control in LEARNED:
        if not args.model or not args.model.is_file():
            parser.error("Öğrenilmiş politika için --model ile mevcut bir checkpoint belirtin.")
        if not (args.scenario or args.replay) or args.kafka:
            parser.error("Öğrenilmiş politika için --scenario veya --replay kullanın. --kafka desteklenmiyor.")
    if args.speed is not None and (not math.isfinite(args.speed) or args.speed <= 0):
        parser.error("Hız pozitif ve sonlu olmalı.")
    settings = json.loads((ROOT / "config/pilot.json").read_text(encoding="utf-8"))
    folder = ROOT / "outputs"
    if args.control in ("qmix","mappo") and args.seed is None and not args.replay:
        args.seed = 511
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
    scenario = args.scenario or (args.replay.resolve().parents[1].name if args.replay else "pilot")
    if args.control == "threshold" and not (args.scenario or args.replay):
        from scenario import new_folder
        folder = new_folder(folder / "adaptive")
    visits, total = run(settings, folder, args.gui, kafka=args.kafka, scenario=scenario, rate=args.speed, control=args.control, model=args.model)
    if args.scenario or args.replay:
        summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        print(f"Planlanan: {summary['planned']} | Giren: {summary['departed']} | "
              f"Giremeyen: {summary['not_departed']} | Girip varamayan: {summary['incomplete_after_departure']} | "
              f"Teleport: {summary['teleports']} | En uzun kalkış gecikmesi (sn): {summary['max_depart_delay_s']}")
    else:
        print("İzci, giriş şeritlerinde ilk kez:", " -> ".join(f"{k} ({v} sn)" for k, v in visits.items()))
    print(f"Varış sayısı: {total} | Çıktılar: {folder}")
