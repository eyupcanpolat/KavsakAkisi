"""Kavşak Akışı yerel 3B izleyicisini gerçek bir SUMO koşusuyla başlat."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from threading import Event

from pilot import FIXED, LEARNED, ROOT, SUMO_DIR, run
from scenario import prepare_scenario
from viewer3d.geometry import export_network
from viewer3d.server import Viewer, serve


def selected_weights(path, method):
    spec = json.loads(path.read_text(encoding="utf-8"))["models"][method]
    model = path.parent / spec["weights"]
    if hashlib.sha256(model.read_bytes()).hexdigest() != spec["model_sha256"]:
        raise ValueError(f"Sabitlenen ağırlığın özeti değişmiş: {model}")
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=("S1", "S2", "S3"), default="S1")
    parser.add_argument("--control", choices=(FIXED,"threshold",*LEARNED), default=FIXED)
    parser.add_argument("--seed", type=int, default=511)
    parser.add_argument("--speed", type=float, default=2.)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--selection", type=Path, default=ROOT/"outputs/experiments/final-v1/selection.json")
    parser.add_argument("--model", type=Path)
    parser.add_argument("--gui", action="store_true", help="SUMO-GUI penceresini de aç")
    args = parser.parse_args()
    if not (0 <= args.seed <= 2147483647 and math.isfinite(args.speed) and args.speed > 0
            and 0 <= args.port <= 65535):
        parser.error("Tohum, hız veya bağlantı noktası geçersiz.")
    try:
        model = (args.model or selected_weights(args.selection, args.control)) if args.control in LEARNED else None
        if model and not model.is_file():
            raise FileNotFoundError(model)
        base = json.loads((ROOT/"config/pilot.json").read_text(encoding="utf8"))
        geometry = export_network(SUMO_DIR / base["network"], base["view_bounds"], base["signals"])
        viewer = Viewer(geometry, args.scenario, args.control, args.speed)
        with serve(viewer, args.port) as port:
            config, folder = prepare_scenario(dict(base, seed=args.seed), ROOT/f"config/scenarios/{args.scenario}.json",
                                              ROOT/"outputs/viewer3d")
            print(f"3B izleyici: http://127.0.0.1:{port}/  |  Çıktılar: {folder}", flush=True)
            run(config, folder, args.gui, scenario=args.scenario, rate=args.speed,
                control=args.control, model=model, viewer=viewer)
            viewer.finish()
            print("Simülasyon tamamlandı. İzleyiciyi kapatmak için Ctrl+C.", flush=True)
            Event().wait()
    except KeyboardInterrupt:
        pass
    except (FileNotFoundError, OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
