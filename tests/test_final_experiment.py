import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


@unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch gerekli")
class FinalExperimentTests(unittest.TestCase):
    def test_protocol_migrates_only_known_clock_fix(self):
        from rl.final_experiment import PRE_CLOCK_FIX, PRE_VIEWER, record_protocol
        from rl.validation import read, store

        with TemporaryDirectory() as temp:
            path = Path(temp) / "reproducibility.json"
            baseline = {"files": PRE_VIEWER | PRE_CLOCK_FIX | {"rl/train.py":"same"}, "seeds":[101, 202, 303]}
            protocol = dict(baseline, files=dict.fromkeys(PRE_VIEWER | PRE_CLOCK_FIX, "updated") | {"rl/train.py":"same"})
            store(path, baseline)
            with self.assertRaises(ValueError):
                record_protocol(path, dict(protocol, seeds=[101]))
            self.assertEqual(read(path), baseline)
            updated = record_protocol(path, protocol)
            self.assertEqual(updated["compatible_revisions"][0]["previous_files"], PRE_CLOCK_FIX)
            self.assertEqual(updated["compatible_revisions"][1]["previous_files"], PRE_VIEWER)
            self.assertEqual(record_protocol(path, protocol), updated)
            store(path, dict(protocol, files=protocol["files"] | PRE_VIEWER,
                             compatible_revisions=updated["compatible_revisions"][:1]))
            self.assertEqual(record_protocol(path, protocol), updated)
            with self.assertRaises(ValueError):
                record_protocol(path, dict(protocol, files=protocol["files"] | {"rl/train.py":"changed"}))

    def test_retry_keeps_completed_run_and_replays_failed_threshold(self):
        from rl import final_experiment as final

        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            source, failed, retry = (root / name for name in ("source", "failed", "retry"))
            for folder in (source, failed, retry):
                folder.mkdir()
            state = root / "state"
            state.mkdir()
            fixed = state / "S1-511-fixed.json"
            threshold = state / "S1-511-threshold.json"
            final.store(state / "S1-511-input.json", dict(folder="source", inputs={}))
            final.store(fixed, dict(scenario="S1", seed=511, control="fixed"))
            final.store(source / "config.json", {})
            final.store(retry / "summary.json", {})
            run = Mock(side_effect=[TimeoutError("missing K1"), None])
            with (patch.multiple(final, SCENARIO_NAMES=("S1",), TEST_SEEDS=(511,), METHODS=("fixed","threshold"),
                                 run=run, inputs=Mock(return_value={}), pipeline=Mock(return_value={}),
                                 control_metrics=Mock(return_value={}), artifact_hashes=Mock(return_value={}),
                                 replay=Mock(side_effect=[({},failed),({},retry)])),
                  patch.object(final, "verify_run") as verify):
                with self.assertRaises(TimeoutError):
                    final.evaluate(root, {}, {"models":{}})
                self.assertFalse(threshold.with_suffix(".simulated").exists())
                result = final.evaluate(root, {}, {"models":{}})
                self.assertEqual(final.evaluate(root, {}, {"models":{}}), result)
            self.assertEqual([c.args[1] for c in run.call_args_list], [failed, retry])
            self.assertEqual(verify.call_count, 5)
            self.assertEqual(result[1]["folder"], "retry")
            self.assertTrue((failed / "run.log").exists())
            self.assertEqual(final.read(fixed), result[0])

    def test_common_training_budget_and_seed_isolation(self):
        from rl.final_experiment import training_configs

        configs = training_configs([731, 811])
        self.assertEqual(len(configs), 6)
        for (method, seed), cfg in configs.items():
            self.assertEqual((cfg["episodes"], cfg["seed"], cfg["validation"]), (300, seed, [511, 512]))
            self.assertFalse(set(cfg["train"]) & {101, 202, 303, 511, 512})
            self.assertEqual(cfg["scenarios"], configs["madqn", 731]["scenarios"])
            if method != "mappo":
                self.assertEqual(cfg["explore_episodes"], 300)
        with self.assertRaises(ValueError):
            training_configs([101])

    def test_weights_only_package_preserves_greedy_actions(self):
        from rl import dqn, team
        from rl.env import AGENTS, DIM
        from rl.final_experiment import checkpoint, export_policy, load_policy, training_configs

        for (method, _), cfg in training_configs([731]).items():
            with self.subTest(method=method), TemporaryDirectory() as tmp:
                full, compact = Path(tmp) / "full.pt", Path(tmp) / "compact.pt"
                if method == "madqn":
                    dqn.save(full, cfg, dqn.agents(cfg, "cpu"), 10, 0., [{"episode": 10}])
                else:
                    team.save(full, team.create(cfg), [{"episode": 10}])
                data, before = load_policy(full, method)
                export_policy(compact, method, data)
                exported, after = load_policy(compact, method)
                self.assertNotIn("optimizer", exported)
                self.assertNotIn("memory", exported)
                self.assertNotIn("history", exported)
                for j in AGENTS:
                    x, mask = [0.] * DIM, [True, False, True]
                    with dqn.torch.no_grad():
                        self.assertEqual(before.decide(j, x, mask), after.decide(j, x, mask))
                self.assertLess(compact.stat().st_size, full.stat().st_size)
                if method == "madqn":
                    self.assertTrue(all(set(agent) == {"online"} for agent in checkpoint(compact)["agents"].values()))

    def test_paired_metrics_keep_zero_and_missing_distinct(self):
        from rl.final_report import comparison_rows

        common = dict(scenario="S1", seed=101, network_sha256="n", config_sha256="c", routes_sha256="r")
        rows = [dict(common, control="fixed", unfinished=0, mean_waiting_s=40),
                dict(common, control="threshold", unfinished=1, mean_waiting_s=30),
                dict(common, control="qmix", unfinished=2, mean_waiting_s=None)]
        pairs = {(r["control"], r["reference"], r["metric"]): r for r in comparison_rows(rows)}
        self.assertEqual(pairs["threshold", "fixed", "mean_waiting_s"]["pct"], -25)
        self.assertEqual(pairs["qmix", "threshold", "unfinished"]["delta"], 1)
        self.assertIsNone(pairs["qmix", "fixed", "unfinished"]["pct"])
        self.assertIsNone(pairs["qmix", "threshold", "mean_waiting_s"]["delta"])
        rows[-1]["routes_sha256"] = "different"
        with self.assertRaises(ValueError):
            comparison_rows(rows)
