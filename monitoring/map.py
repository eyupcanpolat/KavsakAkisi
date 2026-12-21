"""SUMO ağındaki gerçek metre koordinatlarından çevrimdışı koridor haritası."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import sumo


def draw():
    root = Path(__file__).resolve().parents[1]
    config = json.loads((root/"config/pilot.json").read_text())
    net = ET.parse(Path(sumo.SUMO_HOME)/config["network"])
    edges = {e.get("id"):e for e in net.findall("edge") if not e.get("function")}
    junctions = {j.get("id"):(float(j.get("x")),float(j.get("y"))) for j in net.findall("junction")}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 360" font-family="Arial" fill="#eef6ff">',
           '<rect width="540" height="360" fill="#101d30"/>']
    route = set(ET.parse(root/config["routes"]).find("route").get("edges").split())
    for key,edge in sorted(edges.items(),key=lambda item:item[0] in route):
        lane = edge.find("lane")
        if not lane.get("shape") or "passenger" in lane.get("disallow",""):
            continue
        path = [tuple(map(float,p.split(",")[:2])) for p in lane.get("shape").split()]
        if not any(1230<x<1910 and 590<y<1100 for x,y in path):
            continue
        color,width = ("#6296cd",8) if key in route else ("#334c65",3)
        points = " ".join(f"{x-1300:.1f},{1020-y:.1f}" for x,y in path)
        svg.append(f'<polyline points="{points}" stroke="{color}" stroke-width="{width}" fill="none" stroke-linecap="round"/>')
    for (name,signal),color in zip(config["signals"].items(),["#73B8FF","#AC9BFF","#58D2DB"]):
        nodes = {edges[c.get("from")].get("to") for c in net.findall("connection")
                 if c.get("tl")==signal and c.get("from") in edges}
        x,y = (sum(q)/len(q) for q in zip(*(junctions[n] for n in nodes)))
        svg.append(f'<g transform="translate({x-1300:.1f} {1020-y:.1f})">'
                   f'<circle r="13" fill="{color}" stroke="#111827" stroke-width="5"/>'
                   f'<text x="20" y="12" font-weight="bold" font-size="30">{name}</text></g>')
    svg.extend(['<text x="22" y="42" font-size="25">Rudower Chaussee</text>',
                '<path stroke="#eee" stroke-width="3" d="M25 80h100"/>',
                '<text x="29" y="109" font-size="21">100 m</text>',
                '<text x="255" y="338" font-size="18">© OpenStreetMap katkıcıları</text></svg>'])
    Path(__file__).with_name("corridor.svg").write_text("\n".join(svg),encoding="utf8")


if __name__=="__main__":
    draw()
