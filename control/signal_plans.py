"""Sadece doğal çevrim başında, geçen süreyi koruyarak değiştir."""
import json
from pathlib import Path

CFG = json.loads((Path(__file__).resolve().parents[1]/"config/control.json").read_text())
PLANS = ("fixed", "main", "side")


def inventory(signal):
    import traci
    t = traci.trafficlight
    program = t.getProgram(signal)
    logic = next(p for p in t.getAllProgramLogics(signal) if p.programID == program)
    return dict(signal=signal, program=program, type=logic.type,
                phases=[[p.duration, p.state] for p in logic.phases],
                links=t.getControlledLinks(signal))


def install(j, signal):
    import traci
    t = traci.trafficlight
    actual = inventory(signal)
    expected = json.loads((Path(__file__).with_name("network.json")).read_text())[j]
    if actual["program"] != "fixed" or actual["phases"] != expected["phases"] or (
            signal != expected["signal"] or json.loads(json.dumps(actual["links"])) != expected["links"]):
        raise ValueError(f"{j} sinyal programı veya bağlantıları farklı")
    spec = CFG["plans"][j]
    if spec["phases"] != ([3,6,9] if j=="K2" else [0,6]):
        raise ValueError("Beklenmeyen faz eşlemesi")
    phases = actual["phases"]
    for name in PLANS:
        durations = [d for d, _ in phases]
        for i, value, base in zip(spec["phases"], spec[name], spec["fixed"], strict=True):
            low, high = spec["limits"]
            if durations[i] != base or not 11 <= low <= value <= high <= 28:
                raise ValueError("Yeşil süre sınırı")
            durations[i] = value
        if sum(durations) != 90:
            raise ValueError("Çevrim süresi")
        if name != "fixed":
            t.setProgramLogic(signal, t.Logic(name, 0, 0,
                [t.Phase(d, pair[1]) for d, pair in zip(durations, phases)]))
    t.setProgram(signal, "fixed")
    if t.getProgram(signal) != "fixed" or t.getPhase(signal) != 0 or t.getNextSwitch(signal) != phases[0][0]:
        raise RuntimeError("Başlangıç planı değişti")


def switch(signal, target):
    import traci
    t = traci.trafficlight
    if target not in PLANS:
        raise ValueError(target)
    if t.getProgram(signal) == target:
        return
    if t.getPhase(signal) != 0 or t.getSpentDuration(signal) != 1:
        raise RuntimeError("Çevrim sınırı dışında")
    from streaming.schemas import utc
    state = t.getRedYellowGreenState(signal)
    duration = next(p for p in t.getAllProgramLogics(signal) if p.programID == target).phases[0].duration
    t.setProgram(signal, target)
    t.setPhaseDuration(signal, duration-1)
    applied = utc()
    result = dict(actual_plan=t.getProgram(signal), phase=t.getPhase(signal),
                  duration_s=t.getPhaseDuration(signal), next_switch_s=t.getNextSwitch(signal),
                  state=t.getRedYellowGreenState(signal))
    if (result["actual_plan"] != target or result["phase"] != 0 or result["state"] != state or
            result["duration_s"] != duration or result["next_switch_s"] != traci.simulation.getTime()+duration-1):
        raise RuntimeError(f"TraCI doğrulama hatası {result}")
    return dict(result, applied_at_utc=applied, verified_at_utc=utc(), verified=True)
