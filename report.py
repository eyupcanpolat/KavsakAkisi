"""Toplu deneyin ölçümlerinden Türkçe Markdown raporu üretir."""
import statistics as st
from collections import defaultdict


LABELS = {
    "p95_wait_s":"P95 bekleme (sn)", "main_wait_s":"Ana bekleme (sn)", "side_wait_s":"Yan bekleme (sn)",
    "planned": "Planlanan araç", "departed": "Giren araç", "arrived": "Varan araç",
    "unfinished": "Tamamlanmayan", "completion_pct": "Tamamlanma (%)",
    "mean_waiting_s": "Bekleme (sn/araç)", "mean_duration_s": "Seyahat (sn/araç)",
    "mean_time_loss_s": "Zaman kaybı (sn/araç)", "mean_queue_vehicles": "Duran (araç)",
    "max_queue_vehicles": "Tepe (araç)", "mean_speed_m_s": "Hız (m/s)",
    "mean_occupancy_pct": "Doluluk (%)", "mean_snapshot_waiting_s": "Anlık bekleme (sn/kavşak)",
    "total_stops": "Duruş", "stops_per_vehicle": "Duruş/araç", "waiting_count": "SUMO waitingCount",
    "co2_total_kg": "CO₂ (kg)", "co2_per_vehicle_g": "CO₂ (g/araç)", "co2_g_km": "CO₂ (g/km)",
    "active_veh_s": "Aktif araç/sn", "active_veh_h": "Aktif araç/sa",
    "full_veh_s": "Tümü araç/sn", "full_veh_h": "Tümü araç/sa",
    "mean_depart_delay_s": "Kalkış gecikmesi (sn)", "last_arrival_s": "Son varış (sn)",
    "teleports": "Teleport", "veh_h": "Araç/sa", "veh_s": "Araç/sn", "arrivals": "Varış"
}


def fmt(x):
    return "—" if x is None else f"{x:.3f}".replace(".", ",")


def table(lines, title, columns, records):
    lines.extend(["", "## " + title, "", "| " + " | ".join(columns) + " |",
                  "|" + "---|" * len(columns)])
    for row in records:
        lines.append("| " + " | ".join(map(str, row)) + " |")


def grouped(rows, keys, metrics):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in keys)].append(row)
    for key, items in groups.items():
        values = []
        for metric in metrics:
            valid = [r[metric] for r in items if r[metric] is not None]
            values.append(fmt(st.mean(valid) if valid else None))
        yield [*key, len(items), *values]


def write_report(target, manifest, runs, summary, comparisons, periods, junctions):
    good = [r for r in runs if r["status"] == "ok"]
    lines = ["# Kavşak Akışı deney raporu", "",
             f"Deney {target.name} · {manifest['sumo']} · Python {manifest['python']}",
             "", f"Kontrol {manifest['control']} · Tohumlar {', '.join(map(str, manifest['seeds']))} · "
             f"Başarılı koşu {len(good)}/{len(runs)}", ""]
    if len(good) != len(runs):
        lines.append("**Eksik deney.** Yalnızca başarılı koşular ve ortak tohumlar değerlendirildi.")
    for name in manifest["scenarios"]:
        example = next((r for r in good if r["scenario"] == name), None)
        if not example:
            continue
        d = manifest["demands"][name]
        rates = ", ".join(f"{k} {v}" for k, v in d["vehicles_per_hour"].items())
        lines.append(f"- **{name}** · {d['demand_seconds']} sn talep, {d['clearance_seconds']} sn boşalma. "
                     f"Temel hacimler (araç/sa) {rates}.")
        for event in d.get("increases", []):
            for route, rate in event["vehicles_per_hour"].items():
                lines.append(f"  - {event['start']}–{event['end']} sn arasında {route} {rate} araç/sa.")
        if "incident" in d:
            e = d["incident"]
            lines.append(f"  - {e['start']}–{e['end']} sn arasında {e['lane']} otomobillere kapalı.")
    table(lines, "Genel performans, duruş ve emisyon",
          ["Senaryo", "Ölçüm", "n", "Ortalama", "Örnek SS", "Min", "Maks"],
          ([r["scenario"], LABELS[r["metric"]], r["n"], *[fmt(r[k]) for k in ("mean","sd","min","max")]]
           for r in summary if r["metric"] in LABELS))
    measures = ["mean_queue_vehicles", "max_queue_vehicles", "mean_speed_m_s",
                "mean_occupancy_pct", "mean_snapshot_waiting_s"]
    table(lines, "Aktif dönemde kavşaklar", ["Senaryo", "Kavşak", "n", *map(LABELS.get, measures)],
          grouped([r for r in junctions if r["scope"] == "active"], ["scenario", "junction"], measures))
    measures = ["arrivals", "veh_s", "veh_h", *measures]
    table(lines, "Dönem ortalamaları", ["Senaryo", "Dönem", "Başlangıç (sn)", "Bitiş (sn)", "n", *map(LABELS.get, measures)],
          grouped(periods, ["scenario", "phase", "start_s", "end_s"], measures))
    if comparisons:
        table(lines, "Eşleşen tohumlarda S1 karşılaştırması",
              ["Senaryo", "Ölçüm", "Çift", "S1", "Senaryo ort.", "Fark", "Değişim (%)"],
              ([r["scenario"], LABELS[r["metric"]], r["n"],
                *[fmt(r[k]) for k in ("baseline","mean","difference","change_pct")]]
               for r in comparisons if r["metric"] in LABELS))
    lines.extend(["", "## Veri kalitesi ve sınırlamalar", ""])
    for r in runs:
        name = f"{r['scenario']} / {r['seed']}"
        if r["status"] != "ok":
            lines.append(f"- {name} başarısız. {r['error']}")
        else:
            lines.append(f"- {name} · {r['arrived']}/{r['planned']} varış, {r['teleports']} teleport, "
                         f"waitingCount ile farklılık gösteren {r['stop_mismatches']} araç. "
                         f"Emisyon sınıfı {r['emission_class']}.")
    lines.extend(["", "Talep sentetiktir. CO₂ model tahminidir. Sonuçlar seçilen tohumlarla sınırlıdır.",
                  "Kavşak ortalamaları boşalmayı dışlar. Hız araç sayısıyla ağırlıklıdır. Tepe değerleri koşu maksimumlarının ortalamasıdır.",
                  "Duruş eşiği ≤ 0,10 m/s, yeniden hareket eşiği ≥ 0,20 m/s. Kısa hızlanmalar SUMO waitingCount ile fark yaratabilir.",
                  "Saniyelik hız örnekleri kısa duruşları kaçırabilir. Akış hesabı varış zamanını kullanır ve sağ sınırı dışlar.",
                  "Tek gözlemde örnek sapma, sıfır referansta yüzde değişim tanımsızdır. Eksik değerler — ile gösterilir."])
    (target / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def paired_report(target,runs):
    metrics = ["mean_waiting_s","mean_duration_s","mean_time_loss_s","mean_queue_vehicles",
               "max_queue_vehicles","mean_speed_m_s","mean_occupancy_pct","active_veh_h","full_veh_h",
               "total_stops","co2_total_kg","arrived","unfinished","teleports","changes"]
    metrics.extend(k for k in ("main_wait_s","side_wait_s","p95_wait_s")
                   if all(k in r for r in runs if r["status"]=="ok"))
    names = dict(LABELS,changes="Plan değişimi")
    method = next((r["control"].upper() for r in runs if r["control"] in ("madqn","qmix","mappo")), "Eşik")
    title = "Sabit ve "+method if method!="Eşik" else "Sabit ve eşik tabanlı kontrol"
    lines = ["# "+title, "",
             f"Yalnız aynı girdilerle tamamlanan çiftler. Fark, {method} ortalaması eksi sabit ortalaması.",
             "Talep sentetiktir. CO₂ model tahminidir. Trafik süreleri simülasyon saniyesidir."]
    for scenario in sorted({r["scenario"] for r in runs}):
        pairs = [(a,b) for a,b in zip(runs[::2],runs[1::2]) if a["scenario"]==scenario and
                 a["status"]==b["status"]=="ok" and a["seed"]==b["seed"]]
        rows = []
        for k in metrics:
            valid = [(a[k],b[k]) for a,b in pairs if a[k] is not None and b[k] is not None]
            if valid:
                x,y = map(st.mean,zip(*valid))
                rows.append([names[k],len(valid),fmt(x),fmt(y),fmt(y-x)])
        table(lines,scenario,["Ölçüm","Çift","Sabit",method,"Fark"],rows)
    for r in runs:
        if r["status"]!="ok":
            lines.append(f"- {r['scenario']} {r['seed']} {r['control']} başarısız. {r['error']}")
    (target/"report.md").write_text("\n".join(lines)+"\n",encoding="utf8")
