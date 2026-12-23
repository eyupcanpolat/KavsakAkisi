"""SUMO ağının koridor kesiti. Dünya birimi metre, kuzey eksi Z."""
from collections import defaultdict
from statistics import median
from xml.etree import ElementTree as ET
import math


def world(x, y, origin):
    return round(x - origin[0], 3), round(origin[1] - y, 3)


def shape(text):
    return [tuple(map(float, p.split(",")[:2])) for p in text.split()]


def in_view(points, bounds):
    x, y = zip(*points)
    left, bottom, right, top = bounds
    return max(x) >= left and min(x) <= right and max(y) >= bottom and min(y) <= top


def lane_kind(edge, lane):
    classes = set(lane.get("allow", "").split())
    if edge.get("function") == "crossing":
        return "crossing"
    if edge.get("function") == "walkingarea":
        return "walk_area"
    if classes == {"pedestrian"}:
        return "walk"
    if classes and classes <= {"tram", "rail", "rail_urban", "rail_electric"}:
        return "rail"
    if classes and classes <= {"bicycle", "pedestrian"}:
        return "walk"
    return "internal" if edge.get("function") == "internal" else "road"


def export_network(path, bounds, signals):
    root = ET.parse(path).getroot()
    left, bottom, right, top = bounds
    origin = ((left + right) / 2, (bottom + top) / 2)
    limits = left-75, bottom-75, right+75, top+75
    lanes, visible = {}, []
    for edge in root.findall("edge"):
        previous = None
        for lane in edge.findall("lane"):
            points = shape(lane.get("shape", ""))
            if len(points) < 2 or not in_view(points, limits):
                continue
            lane_id = lane.attrib["id"]
            kind = lane_kind(edge, lane)
            width = float(lane.get("width", "3.2"))
            record = dict(id=lane_id, kind=kind, width=width, points=[world(*p, origin) for p in points],
                          divider=kind == previous == "road")
            visible.append(record)
            lanes[lane_id] = record
            previous = kind

    polygons = []
    for junction in root.findall("junction"):
        if junction.get("type") == "internal":
            continue
        points = shape(junction.get("shape", ""))
        if len(points) >= 3 and in_view(points, limits):
            polygons.append([world(*p, origin) for p in points])

    by_signal = {signal: defaultdict(set) for signal in signals.values()}
    for connection in root.findall("connection"):
        signal = connection.get("tl")
        if signal in by_signal and "linkIndex" in connection.attrib:
            lane_id = f"{connection.get('from')}_{connection.get('fromLane')}"
            by_signal[signal][lane_id].add(int(connection.get("linkIndex")))

    junctions = {}
    for key, signal in signals.items():
        heads = []
        for lane_id, indices in by_signal[signal].items():
            if lane_id not in lanes:
                raise ValueError(f"{key}: sinyal şeridi görünüm dışında: {lane_id}")
            points = lanes[lane_id]["points"]
            x, z = points[-1]
            px, pz = next((p for p in reversed(points[:-1]) if p != points[-1]), points[-1])
            heading = math.atan2(x-px, z-pz)
            for i, index in enumerate(sorted(indices)):
                heads.append(dict(index=index, lane=lane_id, x=x, z=z, heading=heading,
                                  offset=(i-(len(indices)-1)/2)*.78))
        if not heads:
            raise ValueError(f"{key}: sinyal bağlantısı bulunamadı")
        road_heads = [h for h in heads if lanes[h["lane"]]["kind"] == "road"] or heads
        junctions[key] = dict(signal=signal, heads=heads, center=[median(h[k] for h in road_heads) for k in ("x","z")])
    return dict(origin=origin, bounds=[*world(left, top, origin), *world(right, bottom, origin)],
                lanes=visible, polygons=polygons, junctions=junctions)
