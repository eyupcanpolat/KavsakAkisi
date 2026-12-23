"""Çevrim tabanlı, aynı süreçte tek TraCI bağlantılı ortak ortam."""
import csv
import math
from pathlib import Path

import traci
from traci import constants as tc

import pilot
from control.signal_plans import PLANS, install, switch
from streaming.schemas import CONFIG

AGENTS = ("K1", "K2", "K3")
DIM = 15
CYCLE = 90


# Beklenen yeşil fazlar, ağın gerçek kontrollü giriş kesimlerine aittir.
APPROACHES = {
    "K1": {"143308542#8":(0,0), "670062907#6":(1,0), "-52081075#2":(2,6), "142575674#3":(2,6)},
    "K2": {"143308542#16":(0,3), "670062908#1":(1,9), "-31050360#2":(2,6)},
    "K3": {"143308552#1":(0,0), "81639675#1":(1,0), "318210361#1":(2,6), "670062909#1":(1,None)}
}


def direction_index(j, edge, separate_exit):
    index, phase = APPROACHES[j][edge]
    name = CONFIG["approaches"][j][edge]
    expected = {"main_forward":0,"main_reverse":1,"main_reverse_exit":1,
                "newton":2,"leibniz":2,"damm":2,"studio":2}
    if expected[name]!=index or (name=="main_reverse_exit") != (phase is None):
        raise ValueError(f"Yön uyuşmazlığı {j} {edge}")
    return None if separate_exit and phase is None else index


def components(stats, w):
    cycle = w.get("cycle")
    if cycle:
        share = w.get("volume_share",0.)
        main = (1-share)/2 + share*stats.get("main_fraction",.5)
        delay_main = -w["delay"]*main*stats["main_delay"]/w["delay_scale"]
        delay_side = -w["delay"]*(1-main)*stats["side_delay"]/w["delay_scale"]
    return dict(queue_cost=-w["queue"]*stats["queue"]/w["queue_scale"],
                delay_cost=0. if cycle else -w["delay"]*stats["stopped_fraction"]/w["delay_scale"],
                main_cost=delay_main if cycle else 0., side_cost=delay_side if cycle else 0.,
                tail_cost=-w["side"]*stats["side_tail" if cycle else "starved"],
                flow_gain=w["flow"]*stats["exits"]/w["flow_scale"],
                change_cost=-w["change"]*stats["changed"])


def reward(stats, weights):
    return sum(components(stats, weights).values())


def norm(x, scale):
    return min(1., max(-1., x / scale)) if x is not None and math.isfinite(x) else 0.


def delays(w):
    counts = [a+b for a,b in zip(w["initial"],w["arrivals"])]
    return sum(w["q"][:2])/max(1,sum(counts[:2])), w["q"][2]/max(1,counts[2])


def reverse_scale(n):
    # Sabit üst sınırda kırpma yok. 20 girişte 0,5.
    return n/(20+n)


def cycle_features(w, plan, age, smooth_reverse=False, duration=CYCLE):
    return (*(norm(q,duration*10) for q in w["q"]),
            *(reverse_scale(v*CYCLE/duration) if smooth_reverse and i==1 else norm(v*CYCLE/duration,20)
              for i,v in enumerate(w["arrivals"])),
            *(norm(v,20) for v in w["peak"]),
            norm(delays(w)[1],duration),
            *(float(plan == p) for p in PLANS), norm(age,360),
            norm(delays(w)[0],duration))


class Corridor:
    agents = AGENTS

    def __init__(self, weights, fast=False):
        self.fast = fast
        self.duration = weights.get("window", CYCLE)
        if not 1 <= self.duration <= CYCLE:
            raise ValueError("Geçersiz pencere")
        self.weights = weights
        self.loop = None
        self.active = False
        self.done = True

    def setup(self, lanes):
        self.groups = {}
        self.lanes = lanes
        self.queue_sum = self.teleports = 0
        if self.fast:
            traci.simulation.subscribe([tc.VAR_TELEPORT_STARTING_VEHICLES_IDS])
        for j, signal in self.signals.items():
            install(j, signal)
            groups = [{}, {}, {}]
            for lane, length in lanes[j].items():
                edge = traci.lane.getEdgeID(lane)
                index = direction_index(j,edge,self.weights.get("separate_exit",False))
                if index is not None:
                    groups[index][lane] = length
            if not all(groups):
                raise ValueError(f"{j} eksik giriş")
            self.groups[j] = groups

    def reset(self, config, folder, gui=False, rate=None, *, viewer=None):
        self.close()
        self.gui = gui
        self.folder = Path(folder)
        self.config = config
        self.signals = config["signals"]
        if set(self.signals) != set(AGENTS) or config["seconds"] < 2*CYCLE:
            raise ValueError("Üç kavşak ve en az iki tam çevrim gerekli")
        self.last = dict.fromkeys(AGENTS, 0)
        self.previous = {j: set() for j in AGENTS}
        self.backlog = dict.fromkeys(AGENTS, 0)
        self.count = dict.fromkeys(AGENTS, 0)
        self.local = {}
        self.records = []
        self.pending = {}
        self.result = None
        self.recent = {}
        self.direction_ids = {j:[set(),set(),set()] for j in AGENTS}
        self._clear()
        traci.start(pilot.sumo_command(config, self.folder, gui, rate))
        self.active = True
        try:
            if gui:
                traci.gui.setBoundary(traci.gui.getIDList()[0], *config["view_bounds"])
            self.loop = pilot.simulation(config, self.folder/"junctions.csv", gui, rate=rate, learning=self, viewer=viewer)
            self.second = next(self.loop)
            self.done = False
            return self.observation(), self.info()
        except BaseException:
            self.close()
            raise

    def _clear(self):
        self.window = {j:dict(q=[0]*3, arrivals=[0]*3, peak=[0]*3,
                              initial=[len(g) for g in self.direction_ids[j]], tail=0) for j in AGENTS}
        self.stats = {j: dict(queue=0, stopped=0, vehicles=0, exits=0, starved=0, changed=0)
                      for j in AGENTS}

    def apply(self, second):
        if not self.pending:
            return
        for j, row in self.pending.items():
            signal = self.signals[j]
            if second != row["selected_s"]+1 or traci.trafficlight.getPhase(signal) != 0 or (
                    traci.trafficlight.getSpentDuration(signal) != 1):
                raise RuntimeError("Doğal çevrim başlangıcı bekleniyordu")
            changed = switch(signal, row["selected"])
            actual = traci.trafficlight.getProgram(signal)
            if actual != row["selected"]:
                raise RuntimeError("Plan uygulanamadı")
            if changed:
                self.last[j] = second
                self.stats[j]["changed"] = 1
            if self.gui:
                print(f"{second} sn | {j} | {row['previous']} -> {actual} | "
                      f"{'uygulandı' if changed else 'korundu'}", flush=True)
            row.update(applied_s=second if changed else None, checked_s=second, actual=actual,
                       phase=0, verified=True)
        self.pending = {}

    def sample(self, second):
        teleported = set(traci.simulation.getSubscriptionResults()[tc.VAR_TELEPORT_STARTING_VEHICLES_IDS]
                         if self.fast else traci.simulation.getStartingTeleportIDList())
        self.teleports += len(teleported)
        if second <= self.config.get("demand",{}).get("demand_seconds",0):
            self.queue_sum += sum(traci.lane.getSubscriptionResults(lane)[tc.LAST_STEP_VEHICLE_HALTING_NUMBER]
                                  for group in self.lanes.values() for lane in group)
        for j in AGENTS:
            groups = self.groups[j]
            cars, queues = [], []
            for group in groups:
                data = [traci.lane.getSubscriptionResults(lane) for lane in group]
                if not all(data):
                    raise RuntimeError("TraCI şerit ölçümü eksik")
                cars.append({v for d in data for v in d[tc.LAST_STEP_VEHICLE_ID_LIST]})
                queues.append(sum(d[tc.LAST_STEP_VEHICLE_HALTING_NUMBER] for d in data))
            w = self.window[j]
            pos = (second-1)%CYCLE
            if pos == CYCLE-self.duration:
                self.recent[j] = dict(q=[0]*3,peak=[0]*3,arrivals=[0]*3,
                                      initial=[len(g) for g in self.direction_ids[j]])
            for i,ids in enumerate(cars):
                w["q"][i] += queues[i]
                w["peak"][i] = max(w["peak"][i],queues[i])
                incoming = len(ids - self.direction_ids[j][i])
                w["arrivals"][i] += incoming
                if pos >= CYCLE-self.duration:
                    rec = self.recent[j]
                    rec["arrivals"][i] += incoming
                    rec["q"][i] += queues[i]
                    rec["peak"][i] = max(rec["peak"][i],queues[i])
            self.direction_ids[j] = cars
            self.backlog[j] = self.backlog[j]+1 if queues[2] else 0
            if self.backlog[j] > self.weights["side_limit"]:
                w["tail"] += queues[2]
            present = set.union(*cars)
            s = self.stats[j]
            s["queue"] += sum(queues)
            s["vehicles"] += len(present)
            s["stopped"] += sum(queues)
            s["exits"] += len(self.previous[j] - present - teleported)
            self.previous[j] = present
            s["starved"] += self.backlog[j] > self.weights["side_limit"]
            if second % CYCLE:
                continue
            _, _, speed, waiting, occupancy = pilot.measure({k:v for g in groups for k,v in g.items()})
            tl, signal = traci.trafficlight, self.signals[j]
            plan = tl.getProgram(signal)
            self.local[j] = (
                *(norm(q, 15) for q in queues),
                norm(len(cars[0] | cars[1]), 40), norm(len(cars[2]), 20),
                norm(waiting, max(1,len(present))*90), norm(speed, 20), norm(occupancy, 100),
                norm(tl.getPhase(signal), 12), norm(tl.getSpentDuration(signal), 30),
                *(float(plan == p) for p in PLANS), norm(second-self.last[j], 360),
                norm(len(present)-self.count[j], 30))
            if self.weights.get("cycle_observation",self.weights.get("cycle")):
                self.local[j] = cycle_features(self.recent[j],plan,second-self.last[j],
                    j=="K3" and self.weights.get("smooth_reverse",False), self.duration)
            self.count[j] = len(present)

    def observation(self):
        return self.local.copy()

    def global_state(self):
        return tuple(x for j in AGENTS for x in self.local[j])

    def action_masks(self):
        return {j: tuple(not self.done and self.second % CYCLE == 0 and
                         (p == self.plan(j) or self.second+1-self.last[j] >= CYCLE)
                         for p in PLANS) for j in AGENTS}

    def plan(self, j):
        return PLANS[self.local[j][10:13].index(1.)]

    def info(self):
        return dict(agents=AGENTS, masks=self.action_masks(), state=self.global_state(), second=self.second)

    def step(self, actions):
        masks = self.action_masks()
        if self.done or set(actions) != set(AGENTS) or any(
                type(a) is not int or not 0 <= a < len(PLANS) or not masks[j][a]
                for j,a in actions.items()):
            raise ValueError("Geçersiz veya maskelenmiş aksiyon")
        self._clear()
        rows = {j: dict(junction=j, selected_s=self.second, previous=self.plan(j),
                        selected=PLANS[actions[j]]) for j in AGENTS}
        self.pending = rows
        result = next(self.loop)
        self.second += CYCLE
        self.done = self.second+CYCLE > self.config["seconds"]
        scores = {}
        for j, s in self.stats.items():
            metrics = dict(queue=s["queue"]/CYCLE, stopped_fraction=s["stopped"]/max(1,s["vehicles"]),
                           exits=s["exits"], changed=s["changed"], starved=s["starved"]/CYCLE)
            w = self.window[j]
            main_delay, side_delay = delays(w)
            metrics.update(main_delay=main_delay, side_delay=side_delay,
                           side_tail=w["tail"] / (CYCLE*self.weights.get("tail_scale",5)),
                           side_queue=w["q"][2]/CYCLE,
                           main_in=sum(w["arrivals"][:2]),side_in=w["arrivals"][2])
            exposure = [x+y for x,y in zip(w["initial"],w["arrivals"])]
            metrics.update(main_fraction=sum(exposure[:2])/max(1,sum(exposure)),
                           reverse_in=w["arrivals"][1])
            metrics.update(components(metrics,self.weights))
            scores[j] = reward(metrics, self.weights)
            self.records.append(dict(rows[j], **metrics, reward=scores[j], end_s=self.second))
        if self.done:
            # Artan süre boyunca son plan korunur. Yarım çevrimden deneyim üretilmez.
            self.result = next(self.loop) if isinstance(result, int) else result
            with (self.folder/"madqn.csv").open("w", newline="", encoding="utf8") as f:
                writer = csv.DictWriter(f, fieldnames=self.records[0])
                writer.writeheader()
                writer.writerows(self.records)
        return self.observation(), scores, False, self.done, dict(self.info(), team=sum(scores.values())/3)

    def close(self):
        self.done = True
        try:
            if self.loop is not None:
                self.loop.close()
                self.loop = None
        finally:
            if self.active:
                self.active = False
                traci.close()
