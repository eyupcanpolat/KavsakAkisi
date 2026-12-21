"""Yalnız boşta olan proje kümesinde gerçek karar servisi kesinti testi."""
import json
from unittest.mock import patch

from control.signal_plans import CFG
from pilot import ROOT, run
from scenario import new_folder
from streaming.integration import compose
from streaming.verify import assert_equal


def main():
    base = json.loads((ROOT/"config/pilot.json").read_text())
    folder = new_folder(ROOT/"outputs"/"outage")
    compose("stop","decision")
    try:
        with patch.dict(CFG,timeout_s=8):
            try:
                run(dict(base,seconds=20),folder,scenario="test-outage",control="threshold")
            except TimeoutError:
                pass
            else:
                raise AssertionError("Yanıt olmadan devam edildi")
        summary = json.loads((folder/"control.json").read_text())
        assert_equal(summary["success"],False,"success")
        assert_equal(summary["timeouts"],1,"timeout")
        assert_equal(summary["changes"],0,"changes")
        assert_equal(json.loads((folder/"producer.json").read_text())["success"],False,"producer")
        print(folder,"timeout OK",flush=True)
    finally:
        compose("up","-d","--no-deps","--wait","decision")


if __name__ == "__main__":
    main()
