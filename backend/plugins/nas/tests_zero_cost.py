# -*- coding: utf-8 -*-
"""零成本代理算法(SynFlow / NASWOT / SNIP / GraSP)单元测试"""
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from nas.algorithms.capabilities import (
    ZERO_COST_CAPABILITIES,
    normalize_capabilities,
    resolve_search_total_steps,
)
from nas.algorithms.darts.eval_model import NetworkCNN
from nas.algorithms.darts.genotypes import DARTS_V2

ZERO_COST_CODES = ["synflow", "naswot", "snip", "grasp"]


def _small_model():
    import torch

    model = NetworkCNN(4, 10, 4, False, DARTS_V2, in_channels=3, drop_path_prob=0.0, in_size=32)
    model.eval()
    return model


def _fake_batch(n=8):
    import torch

    return torch.randn(n, 3, 32, 32), torch.randint(0, 10, (n,))


class _FakeCallbacks:
    def __init__(self):
        self.epochs = []

    def log(self, *args, **kwargs):
        pass

    def heartbeat(self, *args, **kwargs):
        pass

    def on_epoch_start(self, epoch):
        pass

    def on_epoch(self, epoch, metrics):
        self.epochs.append((epoch, metrics))

    def is_cancelled(self):
        return False


class ZeroCostScoreTest(SimpleTestCase):
    def test_synflow_score_finite_and_restores_weights(self):
        import torch

        from nas.algorithms.zero_cost import synflow_score

        model = _small_model()
        before = {k: v.clone() for k, v in model.state_dict().items()}
        score = synflow_score(model, in_size=32)
        self.assertTrue(torch.isfinite(torch.tensor(score)))
        self.assertGreaterEqual(score, 0.0)
        for k, v in model.state_dict().items():
            self.assertTrue(torch.equal(v, before[k]), f"SynFlow 污染了参数 {k}")

    def test_naswot_score_finite(self):
        import torch

        from nas.algorithms.zero_cost import naswot_score

        model = _small_model()
        x, _ = _fake_batch()
        score = naswot_score(model, x, in_size=32)
        self.assertTrue(torch.isfinite(torch.tensor(score)))

    def test_snip_score_finite(self):
        import torch
        import torch.nn as nn

        from nas.algorithms.zero_cost import snip_score

        model = _small_model()
        x, y = _fake_batch()
        score = snip_score(model, x, y, nn.CrossEntropyLoss(), in_size=32)
        self.assertTrue(torch.isfinite(torch.tensor(score)))
        self.assertGreaterEqual(score, 0.0)

    def test_grasp_score_finite(self):
        import torch
        import torch.nn as nn

        from nas.algorithms.zero_cost import grasp_score

        model = _small_model()
        x, y = _fake_batch()
        score = grasp_score(model, x, y, nn.CrossEntropyLoss(), in_size=32)
        self.assertTrue(torch.isfinite(torch.tensor(score)))


class ZeroCostSearchDriverTest(SimpleTestCase):
    def _run(self, code):
        import importlib

        from nas.algorithms.zero_cost import merge_zero_cost_params

        search = importlib.import_module(f"nas.algorithms.{code}.search")
        x, y = _fake_batch()
        task = SimpleNamespace(
            algorithm=None,
            dataset=SimpleNamespace(num_classes=10, image_size=32),
        )
        params = {
            "num_samples": 3, "init_channels": 4, "layers": 4,
            "batch_size": 8, "device": "cpu", "seed": 0,
        }
        callbacks = _FakeCallbacks()
        with patch(
            "nas.algorithms.zero_cost.get_search_loaders",
            return_value=(None, [(x, y)], 3),
        ):
            result = search.run_search(task, params, callbacks)
        return result, callbacks, merge_zero_cost_params(params)

    def test_all_four_drivers(self):
        for code in ZERO_COST_CODES:
            with self.subTest(algorithm=code):
                result, callbacks, _ = self._run(code)
                self.assertIsNotNone(result["genotype"])
                self.assertEqual(len(result["genotype"].normal), 8)
                self.assertEqual(result["samples_evaluated"], 3)
                self.assertEqual(len(result["sample_history"]), 3)
                self.assertEqual(len(callbacks.epochs), 3)
                self.assertIn(result["best_epoch"], [1, 2, 3])
                self.assertTrue(any(h["is_best"] for h in result["sample_history"]))
                for _, metrics in callbacks.epochs:
                    self.assertEqual(metrics["extra"]["phase"], "sample")
                    self.assertIn("score", metrics["extra"])
                    self.assertIn("val_acc_note", metrics["extra"])

    def test_synflow_driver_without_data_batch(self):
        result, _, _ = self._run("synflow")
        self.assertIsNotNone(result["genotype"])


class ZeroCostRegistryTest(SimpleTestCase):
    def test_registry_lists_zero_cost(self):
        from nas.algorithms.registry import list_registered_algorithms

        codes = list_registered_algorithms()
        for code in ZERO_COST_CODES:
            self.assertIn(code, codes)

    def test_runner_modules_load(self):
        from nas.algorithms.registry import load_runner_module

        for code in ZERO_COST_CODES:
            with self.subTest(algorithm=code):
                algo = SimpleNamespace(code=code, entry=f"nas.algorithms.{code}.runner")
                mod = load_runner_module(algo)
                self.assertIsNotNone(mod)
                self.assertTrue(hasattr(mod, "run"))
                self.assertTrue(hasattr(mod, "run_retrain"))
                self.assertTrue(hasattr(mod, "render_artifacts"))


class ZeroCostCapabilitiesTest(SimpleTestCase):
    def test_search_total_steps(self):
        class Algo:
            code = "synflow"
            capabilities = ZERO_COST_CAPABILITIES
            default_params = {"num_samples": 20}

        self.assertEqual(resolve_search_total_steps(Algo(), {"num_samples": 8}), 8)
        self.assertEqual(resolve_search_total_steps(Algo(), {}), 20)

    def test_capabilities_shape(self):
        caps = normalize_capabilities(ZERO_COST_CAPABILITIES)
        self.assertIn("retrain", caps["phases"])
        self.assertIn("arch_viz", caps["features"])
        self.assertEqual(caps["search_steps"], "num_samples")
        self.assertEqual(caps["baseline_peers"], [])

    def test_effective_capabilities_without_db_config(self):
        from nas.algorithms.capabilities import get_effective_capabilities

        for code in ZERO_COST_CODES:
            with self.subTest(algorithm=code):
                algo = SimpleNamespace(code=code, capabilities=None, entry=None)
                caps = get_effective_capabilities(algo)
                self.assertEqual(caps["search_steps"], "num_samples")
                self.assertIn("retrain", caps["phases"])


class ZeroCostPresetTest(SimpleTestCase):
    def test_preset_catalog_and_infer(self):
        from nas.algorithms.presets import get_preset_catalog, infer_search_preset

        for code in ZERO_COST_CODES:
            with self.subTest(algorithm=code):
                algo = SimpleNamespace(code=code, capabilities=ZERO_COST_CAPABILITIES, default_params={})
                catalog = get_preset_catalog(algo)
                self.assertIsNotNone(catalog)
                self.assertEqual(
                    infer_search_preset(algo, {"num_samples": 8, "init_channels": 8, "layers": 4, "batch_size": 32}),
                    "quick",
                )