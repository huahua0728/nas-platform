# -*- coding: utf-8 -*-
"""GP-BO / BANANAS / NPENAS 算法单元测试"""
from types import SimpleNamespace

import numpy as np
from django.test import SimpleTestCase

from nas.algorithms.capabilities import (
    BANANAS_CAPABILITIES,
    GP_BO_CAPABILITIES,
    NPENAS_CAPABILITIES,
    resolve_search_total_steps,
)
from nas.algorithms.darts.genotypes import DARTS_V1, PRIMITIVES
from nas.algorithms.presets import infer_search_preset
from nas.algorithms.registry import load_runner_module, resolve_runner_module
from nas.algorithms.rsps.genotype_utils import sample_random_genotype
from nas.algorithms.surrogate import (
    GaussianProcess,
    PredictorEnsemble,
    encode_genotype,
    expected_improvement,
)


class GenotypeEncodingTest(SimpleTestCase):
    def test_encoding_dim_fixed(self):
        rng = np.random.default_rng(0)
        g1 = sample_random_genotype(steps=4, multiplier=4, rng=rng)
        g2 = sample_random_genotype(steps=4, multiplier=4, rng=rng)
        expect_dim = 2 * sum(i + 2 for i in range(4)) * len(PRIMITIVES)
        self.assertEqual(encode_genotype(g1, 4).shape, (expect_dim,))
        self.assertEqual(encode_genotype(g2, 4).shape, (expect_dim,))

    def test_encoding_deterministic_and_discriminative(self):
        rng = np.random.default_rng(1)
        g = sample_random_genotype(steps=4, multiplier=4, rng=rng)
        self.assertTrue(np.array_equal(encode_genotype(g, 4), encode_genotype(g, 4)))
        self.assertFalse(np.array_equal(encode_genotype(g, 4), encode_genotype(DARTS_V1, 4)))

    def test_encoding_onehot_per_edge(self):
        vec = encode_genotype(DARTS_V1, 4)
        # 每条候选边恰好一个 one-hot 位
        self.assertEqual(float(vec.sum()), 2 * sum(i + 2 for i in range(4)))


class GaussianProcessTest(SimpleTestCase):
    def test_fit_predict_interpolates_training_points(self):
        rng = np.random.default_rng(2)
        X = rng.normal(size=(12, 6))
        y = np.sin(X.sum(axis=1)) * 10 + 50
        gp = GaussianProcess(noise=1e-4).fit(X, y)
        mean, std = gp.predict(X)
        self.assertLess(float(np.max(np.abs(mean - y))), 1.0)
        self.assertTrue(np.all(std >= 0))

    def test_ei_prefers_high_mean_and_high_std(self):
        mean = np.array([90.0, 80.0])
        std = np.array([0.1, 5.0])
        ei = expected_improvement(mean, std, best_y=85.0, xi=0.01)
        self.assertGreater(ei[0], 0)
        self.assertGreater(ei[1], 0)
        self.assertEqual(expected_improvement(np.array([10.0]), np.array([0.0]), 85.0).shape, (1,))


class PredictorEnsembleTest(SimpleTestCase):
    def test_ensemble_fits_linear_signal(self):
        rng = np.random.default_rng(3)
        X = rng.normal(size=(40, 8)).astype(np.float32)
        w = rng.normal(size=8)
        y = X @ w + 60.0
        ens = PredictorEnsemble(num_members=2, epochs=80, seed=0).fit(X, y)
        mean, std = ens.predict(X)
        self.assertLess(float(np.mean((mean - y) ** 2)), float(np.var(y)) * 0.5)
        self.assertTrue(np.all(std >= 0))


class BoPredictorCapabilitiesTest(SimpleTestCase):
    def _algo(self, code, caps, defaults):
        return SimpleNamespace(code=code, capabilities=caps, default_params=defaults)

    def test_gp_bo_total_steps(self):
        algo = self._algo("gp_bo", GP_BO_CAPABILITIES, {"warmup_epochs": 2, "num_iterations": 20})
        self.assertEqual(resolve_search_total_steps(algo, {"warmup_epochs": 1, "num_iterations": 4}), 5)
        self.assertEqual(resolve_search_total_steps(algo, {}), 22)

    def test_bananas_total_steps(self):
        algo = self._algo(
            "bananas", BANANAS_CAPABILITIES,
            {"warmup_epochs": 2, "num_init": 8, "num_iterations": 20},
        )
        self.assertEqual(
            resolve_search_total_steps(algo, {"warmup_epochs": 1, "num_init": 4, "num_iterations": 4}), 9,
        )
        self.assertEqual(resolve_search_total_steps(algo, {}), 30)

    def test_npenas_total_steps(self):
        algo = self._algo(
            "npenas", NPENAS_CAPABILITIES,
            {"warmup_epochs": 2, "population_size": 8, "num_generations": 20},
        )
        self.assertEqual(
            resolve_search_total_steps(algo, {"warmup_epochs": 1, "population_size": 4, "num_generations": 4}), 9,
        )
        self.assertEqual(resolve_search_total_steps(algo, {}), 30)

    def test_preset_inference(self):
        cases = [
            ("gp_bo", GP_BO_CAPABILITIES, {"warmup_epochs": 1, "num_iterations": 4, "max_batches": 4, "valid_max_batches": 2}, "quick"),
            ("gp_bo", GP_BO_CAPABILITIES, {"warmup_epochs": 25, "num_iterations": 100}, "paper"),
            ("bananas", BANANAS_CAPABILITIES, {"warmup_epochs": 1, "num_init": 4, "num_iterations": 4, "max_batches": 4}, "quick"),
            ("bananas", BANANAS_CAPABILITIES, {"warmup_epochs": 25, "num_init": 32, "num_iterations": 100}, "paper"),
            ("npenas", NPENAS_CAPABILITIES, {"warmup_epochs": 1, "population_size": 4, "num_generations": 4, "max_batches": 4}, "quick"),
            ("npenas", NPENAS_CAPABILITIES, {"warmup_epochs": 25, "population_size": 50, "num_generations": 100}, "paper"),
        ]
        for code, caps, params, expect in cases:
            algo = self._algo(code, caps, {})
            self.assertEqual(infer_search_preset(algo, params), expect, msg=code)

    def test_search_loop_smoke(self):
        """mock 超网评估, 验证三个算法搜索主循环的步数/历史/最优跟踪"""
        import importlib
        from unittest.mock import patch

        def _acc(g):
            return 50.0 + sum(len(op) for op, _ in g.normal) % 10

        cases = [
            ("gp_bo", {"warmup_epochs": 1, "num_iterations": 4, "candidate_pool_size": 8}, 4, "bo"),
            ("bananas", {"warmup_epochs": 1, "num_init": 3, "num_iterations": 3, "acq_pool_size": 8}, 6, "cycle"),
            ("npenas", {"warmup_epochs": 1, "population_size": 3, "num_generations": 3}, 6, "cycle"),
        ]
        for code, params, n_evals, last_phase in cases:
            mod = importlib.import_module(f"nas.algorithms.{code}.search")
            ctx = {
                "device": "cpu",
                "rng": np.random.default_rng(0),
                "model": SimpleNamespace(_steps=4, _multiplier=4),
                "warmup_epochs": 1,
                "num_classes": 10,
                "in_channels": 3,
            }
            epochs = []
            callbacks = SimpleNamespace(
                is_cancelled=lambda: False,
                on_epoch=lambda e, m: epochs.append((e, m)),
                log=lambda *a, **k: None,
                heartbeat=lambda *a, **k: None,
            )
            task = SimpleNamespace(algorithm=None, dataset=SimpleNamespace(image_size=32))
            with patch.object(mod, "prepare_search", return_value=ctx), \
                    patch.object(mod, "run_warmup", return_value=1), \
                    patch.object(mod, "evaluate_genotype", side_effect=lambda c, g, cb: (0.5, _acc(g))), \
                    patch.object(mod, "measure_derived_network", return_value={"params_m": 1.0, "flops_m": 10.0}):
                result = mod.run_search(task, params, callbacks)
            self.assertEqual(len(epochs), n_evals, msg=code)
            self.assertEqual([e for e, _ in epochs], list(range(2, 2 + n_evals)), msg=code)
            self.assertEqual(epochs[-1][1]["extra"]["phase"], last_phase, msg=code)
            self.assertEqual(result["best_acc"], max(m["val_acc"] for _, m in epochs), msg=code)
            self.assertIsNotNone(result["genotype"], msg=code)

    def test_runner_modules_loadable(self):
        for code in ("gp_bo", "bananas", "npenas"):
            algo = SimpleNamespace(code=code, entry="")
            self.assertEqual(resolve_runner_module(algo), f"nas.algorithms.{code}.runner")
            module = load_runner_module(algo)
            self.assertIsNotNone(module, msg=code)
            self.assertTrue(hasattr(module, "run"))
            self.assertTrue(hasattr(module, "run_retrain"))
            self.assertTrue(hasattr(module, "render_artifacts"))