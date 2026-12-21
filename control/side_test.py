"""Değerlendirme dışında yan yol önceliği ve kısa son pencere kabul testi."""
import json

from pilot import ROOT, run
from scenario import new_folder, prepare_scenario
from streaming.verify import verify, assert_equal


def main():
    target = new_folder(ROOT/"outputs/calibration")
    demand = target/"side_test.json"
    demand.write_text(json.dumps(dict(demand_seconds=100, clearance_seconds=13,
        vehicles_per_hour=dict(newton=1000, damm=300, studio=500))), encoding="utf8")
    base = json.loads((ROOT/"config/pilot.json").read_text())
    config, folder = prepare_scenario(dict(base,seed=409),demand,target)
    run(config,folder,control="threshold",scenario="side_test")
    data = json.loads((folder/"control.json").read_text())
    print(data["active_s"],flush=True)
    assert_equal(data["active_s"]["K1"]["side"],23,"K1 side")
    assert_equal(data["decisions"],36,"decisions")
    return verify(folder)


if __name__ == "__main__":
    main()
