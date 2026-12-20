"""Geçici şerit kısıtlaması ve TraCI üzerinden durum doğrulaması."""
import csv

import traci


class LaneClosure:
    def __init__(self, event, folder, gui, stream=None):
        self.stream = stream
        self.event = event
        self.lane = event["lane"]
        self.gui = gui
        self.log = folder / "events.csv"
        if self.lane not in traci.lane.getIDList():
            raise ValueError(f"Ağda bulunmayan şerit: {self.lane}")
        self.edge = traci.lane.getEdgeID(self.lane)
        self.original = set(traci.lane.getDisallowed(self.lane))
        siblings = [f"{self.edge}_{i}" for i in range(traci.edge.getLaneNumber(self.edge))]
        usable = [lane for lane in siblings if "passenger" not in traci.lane.getDisallowed(lane)]
        if self.lane not in usable or len(usable) < 2:
            raise ValueError(f"İki otomobil şeridi gerekli: {self.edge}")
        self.active = False
        with self.log.open("x", newline="", encoding="utf-8") as file:
            csv.writer(file).writerow(["time_s", "type", "edge", "lane", "action",
                                       "before_disallowed", "requested_disallowed",
                                       "actual_disallowed", "success", "verified"])

    def update(self, second):
        if second == self.event["start"] and not self.active:
            self.change(second, True)
        elif second == self.event["end"] and self.active:
            self.change(second, False)

    def change(self, second, closing):
        before = set(traci.lane.getDisallowed(self.lane))
        target = self.original | {"passenger"} if closing else self.original
        actual = None
        applied = False
        try:
            traci.lane.setDisallowed(self.lane, sorted(target))
            applied = True
            actual = set(traci.lane.getDisallowed(self.lane))
            if actual != target:
                raise RuntimeError(f"Şerit izinleri doğrulanamadı: {self.lane}")
        finally:
            with self.log.open("a", newline="", encoding="utf-8") as file:
                csv.writer(file).writerow([
                    second, self.event["type"], self.edge, self.lane, "start" if closing else "end",
                    " ".join(sorted(before)), " ".join(sorted(target)),
                    " ".join(sorted(actual)) if actual is not None else "", applied, actual == target])
        self.active = closing
        if self.stream:
            self.stream.event("lane_closed" if closing else "lane_opened", second, self.lane)
        for car in traci.vehicle.getIDList():
            if self.edge in traci.vehicle.getRoute(car):
                traci.vehicle.updateBestLanes(car)
        if self.gui:
            self.mark(closing)
        state = "otomobil girişine kapatıldı" if closing else "yeniden açıldı"
        print(f"{second} sn | {self.lane} şeridi {state}.")

    def mark(self, closing):
        marker = "roadwork"
        if closing:
            traci.polygon.add(marker, traci.lane.getShape(self.lane), (255, 75, 0, 220),
                              polygonType="roadwork", layer=10, lineWidth=3)
        else:
            traci.polygon.remove(marker)
        if (marker in traci.polygon.getIDList()) != closing:
            raise RuntimeError("Yol çalışması işareti doğrulanamadı.")
