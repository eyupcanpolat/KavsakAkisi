"""Son TraCI anlık görüntüsünü sunan yerel HTTP sunucusu."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit
import json
import math
import time

import traci
from traci import constants as tc

from viewer3d.geometry import world

WEB = Path(__file__).with_name("web")
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/scene.js": ("scene.js", "text/javascript; charset=utf-8"),
    "/vendor/three.module.min.js": ("vendor/three.module.min.js", "text/javascript; charset=utf-8"),
    "/vendor/three.core.min.js": ("vendor/three.core.min.js", "text/javascript; charset=utf-8"),
    "/vendor/OrbitControls.js": ("vendor/OrbitControls.js", "text/javascript; charset=utf-8"),
    "/vendor/LICENSE": ("vendor/LICENSE", "text/plain; charset=utf-8"),
}
VEHICLE_FIELDS = (tc.VAR_POSITION, tc.VAR_ANGLE, tc.VAR_SPEED)


def encoded(payload):
    return json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


class Viewer:
    def __init__(self, geometry, scenario, method, speed):
        self.geometry = geometry
        self.origin = geometry["origin"]
        self.meta = dict(scenario=scenario, method=method, speed=speed)
        self.frame = dict(sequence=0, status="waiting", second=None, cars=[], junctions={},
                          active=None, speed_kmh=None, closed_lane=None)
        self.dimensions = {}
        self.disabled = False
        self.last_capture = None

    def capture(self, second, junctions, closed_lane):
        if self.disabled:
            return
        try:
            self.sample(second, junctions, closed_lane)
        except Exception as exc:
            self.disabled = True
            self.finish("unavailable")
            print(f"3B telemetri durdu: {exc}", flush=True)

    def sample(self, second, junctions, closed_lane):
        active = set(traci.vehicle.getIDList())
        readings = traci.vehicle.getAllSubscriptionResults()
        for car in active - readings.keys():
            traci.vehicle.subscribe(car, VEHICLE_FIELDS)
        readings = traci.vehicle.getAllSubscriptionResults()
        cars = []
        for car, data in readings.items():
            if car not in active or not all(field in data for field in VEHICLE_FIELDS):
                continue
            x, y = data[tc.VAR_POSITION]
            angle, speed = data[tc.VAR_ANGLE], data[tc.VAR_SPEED]
            if not all(map(math.isfinite, (x,y,angle,speed))) or speed < 0 or angle < 0:
                continue
            if car not in self.dimensions:
                self.dimensions[car] = (traci.vehicle.getLength(car), traci.vehicle.getWidth(car))
            cars.append([car, *world(x,y,self.origin), round(angle, 2), round(speed, 3), *self.dimensions[car]])
        self.dimensions = {k:v for k,v in self.dimensions.items() if k in active}
        now = time.monotonic()
        dt = None if self.last_capture is None else now-self.last_capture
        self.last_capture = now
        self.frame = dict(sequence=self.frame["sequence"]+1, status="live", second=second, cars=cars,
                          active=len(active), speed_kmh=3.6*sum(c[4] for c in cars)/len(cars) if cars else None,
                          junctions=junctions, closed_lane=closed_lane, elapsed_s=dt)

    def finish(self, status="finished"):
        if not self.disabled or status == "unavailable":
            self.frame = dict(self.frame, sequence=self.frame["sequence"]+1, status=status)


@contextmanager
def serve(viewer, port):
    assets = {url: ((WEB / file).read_bytes(), mime) for url, (file, mime) in STATIC.items()}
    assets["/api/network"] = (encoded(dict(viewer.geometry, **viewer.meta)), "application/json")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlsplit(self.path)
            if url.path == "/api/frame":
                frame = viewer.frame
                after = parse_qs(url.query).get("after", [""])[0]
                if after == str(frame["sequence"]):
                    self.send_response(204)
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                body, mime = encoded(frame), "application/json"
            elif url.path in assets:
                body, mime = assets[url.path]
            else:
                self.send_error(404)
                return
            try:
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store" if url.path == "/api/frame" else "no-cache")
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            worker.join()
