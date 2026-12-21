"""Karar için yalnız tamamlanmış Spark göstergeleri kullanılır."""
import math
import time
from datetime import datetime, timedelta, timezone

from control.signal_plans import CFG, PLANS
from streaming.schemas import CONFIG


def level(score, previous="LOW"):
    if score >= CFG["high_enter"] or previous == "HIGH" and score >= CFG["high_exit"]:
        return "HIGH"
    if score >= CFG["medium_enter"] or previous != "LOW" and score >= CFG["medium_exit"]:
        return "MEDIUM"
    return "LOW"


def pressure(a):
    capacity = min(a["lane_count"]*CFG["queue_per_lane"], a["length_m"]/CFG["vehicle_space_m"])
    return min(1, max(a["mean_queue"]/capacity, a["mean_occupancy"]/CFG["occupancy_pct"]))


def valid(m):
    for key in ("first_produced_at_utc","last_produced_at_utc","processed_at_utc"):
        if datetime.fromisoformat(m[key]).utcoffset() is None:
            return False
    if not (isinstance(m["run_id"],str) and m["run_id"] and ":" not in m["run_id"]
            and isinstance(m["scenario"],str) and m["scenario"] and type(m["seed"]) is int
            and all(type(m[k]) is int for k in ("window_start_s","window_end_s","total_steps","sample_count"))):
        return False
    j = m["junction_id"]
    start, end = m["window_start_s"], m["window_end_s"]
    size = CONFIG["window_seconds"]
    if not (m["schema_version"] == 1 and m["current_plan"] in PLANS and
            m["metric_id"] == f"{m['run_id']}:{j}:{start}:{end}" and
            0 <= start < end == min(start+size, m["total_steps"]) and start % size == 0 and
            m["sample_count"] == end-start and
            set(m["approaches"]) == set(CONFIG["approaches"][j].values())):
        return False
    for a in m["approaches"].values():
        if not (a["sample_count"] == end-start and a["lane_count"] > 0 and a["length_m"] > 0
                and 0 <= a["mean_occupancy"] <= 100 and 0 <= a["mean_queue"] <= a["max_queue"]
                and all(math.isfinite(a[k]) for k in ("mean_queue","length_m","lane_count"))
                and (a["mean_waiting_per_vehicle"] is None or 0 <= a["mean_waiting_per_vehicle"] < math.inf)):
            return False
    return True


class Policy:
    def __init__(self):
        self.states = {}

    def expire(self):
        cutoff = time.monotonic()-CFG["idle_s"]
        self.states = {k:s for k,s in self.states.items() if s["seen"] > cutoff}

    def decide(self, m):
        if m.get("control_method") != "threshold" or not valid(m):
            return
        self.expire()
        key = m["run_id"], m["junction_id"]
        start, end = m["window_start_s"], m["window_end_s"]
        current = m["current_plan"]
        s = self.states.get(key, {})
        identity = (m["scenario"],m["seed"],m["total_steps"])
        if s.get("identity",identity) != identity or start < s.get("end", 0):
            return
        if s.get("end") != start:
            s = {"changed":start, "current":current}
        if s.get("current") != current:
            s["changed"] = start+1
        a = m["approaches"]
        scores = {k:pressure(v) for k,v in a.items() if k != "main_reverse_exit"}
        levels = {k:level(x, s.get("levels",{}).get(k,"LOW")) for k,x in scores.items()}
        ranks = ["LOW","MEDIUM","HIGH"]
        def road(k):
            return "main" if k.startswith("main_") else "side"
        main, side = [max(ranks.index(v) for k,v in levels.items() if road(k)==r)
                      for r in ("main","side")]
        waits = {k:a[k]["mean_waiting_per_vehicle"] or 0 for k in scores}
        longest = max(waits, key=lambda k:(waits[k],k))
        urgent = waits[longest] >= CFG["starvation_s"]
        blocked = a.get("main_reverse_exit",{}).get("mean_occupancy",0) >= CFG["blocked_pct"]
        if blocked:
            candidate, reason = "fixed", "exit_blocked"
        elif urgent:
            candidate, reason = road(longest), "long_wait_"+longest
        elif max(main,side) == 2 and main != side:
            candidate = "main" if main > side else "side"
            reason = "high_"+candidate
        else:
            candidate, reason = "fixed", "balanced"
        count = s.get("count",0)+1 if candidate == s.get("candidate") else 1
        urgent_count = s.get("urgent",0)+1 if urgent and candidate == s.get("candidate") else int(urgent)
        self.states[key] = dict(end=end, identity=identity, seen=time.monotonic(), levels=levels, candidate=candidate,
                                count=count, current=current, changed=s["changed"], urgent=urgent_count)
        requested = current
        if candidate == current or end == m["total_steps"]:
            kind = "KEEP_CURRENT"
        elif count < CFG["consecutive"]:
            kind = "WAIT_HYSTERESIS"
        elif end+1-s["changed"] < CFG["min_interval_s"]:
            kind = "WAIT_MIN_INTERVAL"
        else:
            requested = candidate
            kind = "PREVENT_STARVATION" if urgent_count >= CFG["consecutive"] and not blocked else "CHANGE_PLAN"
        now = datetime.now(timezone.utc)
        return {k:m[k] for k in ("schema_version","run_id","scenario","seed","junction_id",
            "control_method","current_plan","first_produced_at_utc","last_produced_at_utc","processed_at_utc")} | dict(
            decision_id=m["metric_id"]+":threshold", source_metric_id=m["metric_id"],
            source_window_start_s=start, source_window_end_s=end, requested_plan=requested,
            traffic_level=ranks[max(main,side)], decision_type=kind, reason=reason,
            candidate=candidate, consecutive=count, levels=levels, scores=scores, approaches=a,
            decision_at_utc=now.isoformat(), expires_at_utc=(now+timedelta(seconds=CFG["ttl_s"])).isoformat())
