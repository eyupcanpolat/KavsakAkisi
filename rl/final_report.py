"""Nihai koşulardan tablolar, grafikler ve Türkçe deney raporu."""
from collections import Counter
from html import escape
from statistics import mean

from control.results import summarize as control_report
from experiments import statistics, write_csv
from monitoring.history import read as csv_rows
from report import LABELS, fmt, paired_report, table
from rl.env import AGENTS, PLANS

NAMES = dict(fixed="Fixed-Time", threshold="Threshold", madqn="MADQN", qmix="QMIX", mappo="MAPPO")
COLORS = dict(zip(NAMES, ("#73B8FF", "#53D9A1", "#AC9BFF", "#FFBE55", "#FF717B")))
TRAFFIC = ("mean_waiting_s", "p95_wait_s", "main_wait_s", "side_wait_s", "mean_queue_vehicles",
           "max_queue_vehicles", "mean_duration_s", "mean_speed_m_s", "active_veh_h", "full_veh_h",
           "mean_time_loss_s", "mean_occupancy_pct", "total_stops", "co2_total_kg",
           "arrived", "not_departed", "incomplete_after_departure", "unfinished", "teleports", "changes")
STREAM = ("raw_per_s", "unique_per_s", "windows_per_s", "spark_last_mean_ms", "spark_last_p95_ms",
          "total_ms_mean", "total_ms_p95", "verified_total_ms_mean", "verified_total_ms_p95")
LABEL = dict(LABELS, changes="Gerçekleşen plan değişikliği", not_departed="Yola çıkamayan",
             incomplete_after_departure="Yola çıkıp varamayan", raw_per_s="Üretilen kayıt/sn",
             unique_per_s="Tekil işlenen kayıt/sn (kapalı çevrim)", windows_per_s="Kavşak penceresi/sn (kapalı çevrim)",
             spark_last_mean_ms="Son kaynak kaydından Spark çıktısına ortalama (ms)",
             spark_last_p95_ms="Son kaynak kaydından Spark çıktısına P95 (ms)",
             total_ms_mean="Son kaynak kaydından karar kabulüne ortalama (ms)",
             total_ms_p95="Son kaynak kaydından karar kabulüne P95 (ms)",
             verified_total_ms_mean="Son kaynak kaydından plan teyidine ortalama (ms)",
             verified_total_ms_p95="Son kaynak kaydından plan teyidine P95 (ms)")


def comparison_rows(runs):
    indexed = {(r["scenario"], r["seed"], r["control"]): r for r in runs}
    results = []
    for r in runs:
        method = r["control"]
        if method == "fixed":
            continue
        for reference in (("fixed",) if method == "threshold" else ("fixed", "threshold")):
            baseline = indexed[r["scenario"], r["seed"], reference]
            if any(r[k] != baseline[k] for k in ("network_sha256", "config_sha256", "routes_sha256")):
                raise ValueError("Eşleşmeyen koşular karşılaştırılamaz")
            for metric in TRAFFIC:
                value, base = r.get(metric), baseline.get(metric)
                delta = value - base if value is not None and base is not None else None
                results.append(dict(scenario=r["scenario"], seed=r["seed"], control=method, reference=reference,
                                    metric=metric, baseline=base, value=value, delta=delta,
                                    pct=100 * delta / base if delta is not None and base != 0 else None))
    return results


def action_rows(root, runs):
    result = []
    for r in runs:
        method = r["control"]
        if method in ("fixed", "threshold"):
            continue
        records = csv_rows(root / r["folder"] / f"{method}.csv")
        for j in AGENTS:
            rows = [row for row in records if row["junction"] == j]
            if not rows or any(row["verified"] != "True" for row in rows):
                raise ValueError(f"Doğrulanmamış aksiyon kaydı: {r['folder']} / {j}")
            selected = Counter(row["selected"] for row in rows)
            actual = Counter(row["actual"] for row in rows)
            result.append(dict(scenario=r["scenario"], seed=r["seed"], control=method, junction=j,
                               decisions=len(rows), single_plan=len(actual) == 1, dominant=max(actual, key=actual.get),
                               dominant_share=max(actual.values()) / len(rows),
                               changes=sum(int(row["changed"]) for row in rows),
                               **{f"selected_{p}": selected[p] for p in PLANS},
                               **{f"actual_{p}": actual[p] for p in PLANS}))
    return result


def model_report(root, selection):
    lines = ["# Model seçimi", "", selection["reason"], "", selection["formula"], "",
             "Doğrulama S1–S3 ve 511, 512 trafik tohumlarını kapsar.",
             "P, bekleme ölçümlerinin altı koşudaki eşit ağırlıklı ortalamasıdır."]
    table(lines, "Sabitlenen modeller", ["Yöntem", "Eğitim bütçesi", "Bölüm", "Ağ tohumu", "Teleport", "Eksik", "P", "Ağırlık"],
          ([NAMES[m], s["source"], s["episode"], s["seed"], s["teleports"], s["unfinished"], fmt(s["P"]),
            f'`{s["weights"]}`'] for m, s in selection["models"].items()))
    ref = selection["main_reference"]
    table(lines, "Aynı doğrulama koşularında bekleme",
          ["Yöntem", "Genel (sn)", "Ana yol (sn)", "Yan yol (sn)", "P95 (sn)"],
          ([m, *[fmt(s[k]) for k in ("wait", "main", "side", "p95")]]
           for m, s in [("Sürekli ana yol", ref), *((NAMES[m], s) for m, s in selection["models"].items())]))
    lines.extend(["", f"Sürekli ana yol doğrulama referansı {ref['teleports']} teleport, "
                  f"{ref['unfinished']} tamamlanmayan araç, P {fmt(ref['P'])}.",
                  "Bu referans, genel bekleme ile yan yol beklemesi arasındaki ödünleşimi ve öğrenilmiş "
                  "politikaların sürekli bir plan seçme eğilimini yorumlamak için tutulur.",
                  "", "Checkpoint yolları, SHA-256, eğitim ayarları ve adaylar [selection.json](selection.json) dosyasındadır."])
    (root / "model_selection.md").write_text("\n".join(lines) + "\n", encoding="utf8")


def training_charts(root):
    for file in sorted((root / "training").glob("*/*/learning.csv")):
        rows = csv_rows(file)
        method = file.parents[1].name
        fields = {"madqn": ("reward", "loss", "epsilon"), "qmix": ("team_reward", "td_loss", "epsilon"),
                  "mappo": ("team_reward", "critic_loss", "entropy", "entropy_coef")}[method]
        plot = ['<svg xmlns="http://www.w3.org/2000/svg" width="780" height="740" viewBox="0 0 780 740">',
                '<rect width="100%" height="100%" fill="white"/>']
        n = max(int(row["episode"]) for row in rows)
        for i, field in enumerate(fields):
            by_episode = {}
            for row in rows:
                if row.get(field):
                    by_episode.setdefault(int(row["episode"]), []).append(float(row[field]))
            if not by_episode:
                continue
            points = [(episode, mean(samples)) for episode, samples in by_episode.items()]
            lo, hi = min(y for _, y in points), max(y for _, y in points)
            top = 42 + 180 * i
            path = " ".join(f"{92 + 660*(x-1)/max(1,n-1):.2f},{top + 105*(hi-y)/max(1e-10,hi-lo):.2f}"
                            for x, y in points)
            plot.extend([f'<text x="92" y="{top-12}">{NAMES[method]} / {file.parent.name} / {field}</text>',
                         f'<text x="5" y="{top+5}">{hi:.3f}</text><text x="5" y="{top+105}">{lo:.3f}</text>',
                         f'<path d="M92 {top}v105h660" stroke="#556573" fill="none"/>',
                         f'<polyline points="{path}" fill="none" stroke="#24577d" stroke-width="2"/>',
                         f'<text x="92" y="{top+124}">1</text><text x="676" y="{top+124}">Bölüm {n}</text>'])
        file.with_name("curve.svg").write_text("\n".join([*plot, "</svg>"]), encoding="utf8")


def comparison_chart(root, summary):
    fields = ("mean_waiting_s", "p95_wait_s", "side_wait_s", "mean_queue_vehicles",
              "active_veh_h", "co2_total_kg", "unfinished", "teleports")
    plot = ['<svg xmlns="http://www.w3.org/2000/svg" width="840" height="1355" viewBox="0 0 840 1355">',
            '<rect width="100%" height="100%" fill="white"/>']
    for i, (method, color) in enumerate(COLORS.items()):
        x = 85 + 145*i
        plot.append(f'<rect x="{x}" y="14" width="14" height="14" fill="{color}"/>'
                    f'<text x="{x+20}" y="27">{NAMES[method]}</text>')
    by_key = {(r["metric"], r["scenario"], r["control"]): r for r in summary}
    for i, metric in enumerate(fields):
        top = 63 + i*161
        limit = max((r["mean"] + (r["sd"] or 0) for r in summary
                     if r["metric"] == metric and r["mean"] is not None), default=0) or 1
        plot.append(f'<text x="86" y="{top}">{escape(LABEL[metric])}</text>'
                    f'<text x="12" y="{top+20}">{limit:.2f}</text><text x="62" y="{top+119}">0</text>'
                    f'<path d="M80 {top+15}v100h700" fill="none" stroke="#707a82"/>')
        for j, scenario in enumerate(("S1", "S2", "S3")):
            left = 122 + j*226
            plot.append(f'<text x="{left+68}" y="{top+139}">{scenario}</text>')
            for k, method in enumerate(NAMES):
                row = by_key[metric, scenario, method]
                x = left + k*29
                value, sd = row["mean"], row["sd"]
                if value is None:
                    plot.append(f'<text x="{x+4}" y="{top+110}">—</text>')
                    continue
                h = 100 * value / limit
                y = top+115-h
                plot.append(f'<rect x="{x}" y="{y:.2f}" width="23" height="{h:.2f}" fill="{COLORS[method]}">'
                            f'<title>{NAMES[method]} {scenario}, ort. {value:.3f}, n={row["n"]}</title></rect>')
                if sd is not None and sd > 0:
                    a, b = y-100*sd/limit, min(top+115, y+100*sd/limit)
                    plot.append(f'<path d="M{x+8} {a:.2f}h6m-3 0V{b:.2f}m-3 0h6" stroke="#172d40"/>')
    (root / "comparisons.svg").write_text("\n".join([*plot, "</svg>"]), encoding="utf8")


def generate(root, runs, selection):
    pairs = comparison_rows(runs)
    actions = action_rows(root, runs)
    scenarios = sorted({r["scenario"] for r in runs})
    summary = []
    comparisons = []
    for scenario in scenarios:
        for method in NAMES:
            rows = [r for r in runs if r["scenario"] == scenario and r["control"] == method]
            for metric in (*TRAFFIC, *STREAM):
                summary.append(dict(scenario=scenario, control=method, metric=metric,
                                    **statistics([r[metric] for r in rows if r.get(metric) is not None])))
            for reference in ("fixed", "threshold"):
                for metric in TRAFFIC:
                    group = [r for r in pairs if (r["scenario"], r["control"], r["reference"], r["metric"])
                             == (scenario, method, reference, metric)]
                    if group:
                        row = dict(scenario=scenario, control=method, reference=reference, metric=metric)
                        for field in ("delta", "pct"):
                            row.update({f"{field}_{k}": v for k, v in
                                        statistics([r[field] for r in group if r[field] is not None]).items()})
                        comparisons.append(row)
    write_csv(root / "summary.csv", summary, ["scenario", "control", "metric"])
    write_csv(root / "paired_runs.csv", pairs, ["scenario", "seed", "control", "reference", "metric"])
    write_csv(root / "paired_summary.csv", comparisons, ["scenario", "control", "reference", "metric"])
    write_csv(root / "actions.csv", actions, ["scenario", "seed", "control", "junction"])
    baseline = root / "baseline"
    baseline.mkdir(exist_ok=True)
    paired_report(baseline, [r for r in runs if r["control"] in ("fixed", "threshold")])
    control_report(root)
    training_charts(root)
    comparison_chart(root, summary)

    lines = ["# Kavşak Akışı nihai deney raporu", "",
             f"Deney **{root.name}** · {len(runs)} doğrulanmış koşu · S1, S2, S3 · 101, 202, 303.",
             "Her senaryo ve tohumda yöntemler aynı ağ, rota, talep, başlangıç girdileri ve 1 sn simülasyon adımını kullandı.",
             "Öğrenilmiş modeller doğrulama sonrası sabitlendi. Nihai kararlar deterministik ve ağırlıklar sabittir.",
             "", "## Temel karşılaştırma · Fixed-Time ve Threshold", "",
             "[Bağımsız temel deney raporu](baseline/report.md) · [Kapalı çevrim ölçümleri](control_report.md)",
             "", "## Ek karşılaştırma · MADQN, QMIX ve MAPPO", "",
             "[Model seçimi ve sürekli ana yol doğrulama referansı](model_selection.md) · "
             "[Karşılaştırma grafikleri](comparisons.svg)",
             "Sürekli ana yol referansı, kazancın uyarlamadan mı yoksa ana yol ağırlıklı sabit bir plandan mı "
             "kaynaklanabileceğini değerlendirmeye yardımcı olur. Referans doğrulama tohumlarında ölçüldü."]
    columns = ["Senaryo", "Yöntem", "Ölçüm", "n", "Ortalama", "Örnek SS"]
    table(lines, "Trafik ölçümleri",
          columns, ([r["scenario"], NAMES[r["control"]], LABEL[r["metric"]], r["n"], fmt(r["mean"]), fmt(r["sd"])]
                    for r in summary if r["metric"] in TRAFFIC))
    table(lines, "Eşleştirilmiş farklar",
          ["Senaryo", "Yöntem", "Referans", "Ölçüm", "n", "Ortalama fark", "Yüzde n", "Ortalama %"],
          ([r["scenario"], NAMES[r["control"]], NAMES[r["reference"]], LABEL[r["metric"]], r["delta_n"],
            fmt(r["delta_mean"]), r["pct_n"], fmt(r["pct_mean"])]
           for r in comparisons if r["metric"] in ("mean_waiting_s", "side_wait_s", "unfinished", "teleports")))
    lines.extend(["", "Fark yöntem eksi referanstır. Yüzde fark önce eşleştirilmiş tohum bazında hesaplanır. "
                  "Sıfır referans ve eksik ölçümler için yüzde alanı boştur.",
                  "[Tüm eşleştirmeler](paired_runs.csv) ve [eşleştirme özeti](paired_summary.csv)"])
    table(lines, "Keşifsiz plan seçimleri",
          ["Senaryo", "Tohum", "Yöntem", "Kavşak", "Dengeli/ana/yan", "Tek plan", "Baskın plan payı", "Değişim"],
          ([r["scenario"], r["seed"], NAMES[r["control"]], r["junction"],
            "/".join(str(r[f"actual_{p}"]) for p in PLANS), "Evet" if r["single_plan"] else "Hayır",
            fmt(100*r["dominant_share"])+"%", r["changes"]] for r in actions))
    table(lines, "Akış performansı", columns,
          ([r["scenario"], NAMES[r["control"]], LABEL[r["metric"]], r["n"], fmt(r["mean"]), fmt(r["sd"])]
           for r in summary if r["metric"] in STREAM and r["n"]))
    lines.extend(["", "Kafka ve Spark ölçümleri iki temel yöntemin akışını kapsar. Üretim hızı üretici çalışma "
                  "süresine bölünür. Threshold işleme hızları kontrol oturumu süresini kullanır. Spark gecikmesi "
                  "son kaynak kaydından pencere çıktısına kadar iki sistem saatini kullanır.",
                  "Threshold uçtan uca süreleri son kaynak kaydından karar kabulüne, uygulanmış değişimlerde de "
                  "TraCI teyidine kadar ölçülür. RL doğrudan TraCI kullanır. Akış sütunları bu koşularda boştur.",
                  "", "Bekleme ve seyahat süreleri tamamlanan araçları, emisyon ve duruşlar yola çıkan araçları "
                  "kapsar. Talep sentetiktir. CO₂ bir SUMO tahminidir. Üç tohumun ortalaması ve örnek standart "
                  "sapması betimseldir. Tamamlanma ve teleport değerleri beklemeyle birlikte okunmalıdır.",
                  "", "[Koşu CSV](runs.csv) · [Senaryo özeti](summary.csv) · [Aksiyon CSV](actions.csv) · "
                  "[Tekrarlanabilirlik](reproducibility.json)"])
    (root / "report.md").write_text("\n".join(lines) + "\n", encoding="utf8")
