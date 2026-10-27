# -*- coding: utf-8 -*-
"""AmoebaNet / MnasNet 算法单元测试"""
from types import SimpleNamespace

from django.test import SimpleTestCase

from nas.algorithms.capabilities import (
    AMOEBANET_CAPABILITIES,
    MNASNET_CAPABILITIES,
    normalize_capabilities,
    resolve_search_total_steps,
)
from nas.algorithms.rl_nas.multi_objective import compute_mnas_reward


class MnasMultiObjectiveTest(SimpleTestCase):
    def test_reward_prefers_smaller_model_at_same_acc(self):
        high_cost = compute_mnas_reward(80.0, params_m=2.0, flops_m=100.0)
        low_cost = compute_mnas_reward(80.0, params_m=0.5, flops_m=20.0)
        self.assertGreater(low_cost, high_cost)

    def test_reward_trades_acc_for_efficiency(self):
        acc_only = compute_mnas_reward(85.0, params_m=5.0, flops_m=200.0, params_penalty=1.0, flops_penalty=1.0)
        balanced = compute_mnas_reward(82.0, params_m=0.8, flops_m=30.0, params_penalty=1.0, flops_penalty=1.0)
        self.assertIsInstance(acc_only, float)
        self.assertIsInstance(balanced, float)


class AmoebanetCapabilitiesTest(SimpleTestCase):
    def test_amoebanet_search_total_steps(self):
        class Algo:
            code = "amoebanet"
            capabilities = AMOEBANET_CAPABILITIES
            default_params = {"warmup_epochs": 2, "population_size": 8, "num_cycles": 20}

        self.assertEqual(
            resolve_search_total_steps(Algo(), {"warmup_epochs": 1, "population_size": 4, "num_cycles": 4}),
            9,
        )
        self.assertEqual(resolve_search_total_steps(Algo(), {}), 30)

    def test_amoebanet_capabilities_shape(self):
        caps = normalize_capabilities(AMOEBANET_CAPABILITIES)
        self.assertIn("retrain", caps["phases"])
        self.assertIn("arch_viz", caps["features"])
        self.assertEqual(caps["baseline_peers"], ["re"])


class MnasnetCapabilitiesTest(SimpleTestCase):
    def test_mnasnet_search_total_steps(self):
        class Algo:
            code = "mnasnet"
            capabilities = MNASNET_CAPABILITIES
            default_params = {"warmup_epochs": 2, "controller_steps": 20}

        self.assertEqual(
            resolve_search_total_steps(Algo(), {"warmup_epochs": 1, "controller_steps": 5}),
            6,
        )
        self.assertEqual(resolve_search_total_steps(Algo(), {}), 22)

    def test_mnasnet_capabilities_shape(self):
        caps = normalize_capabilities(MNASNET_CAPABILITIES)
        self.assertIn("retrain", caps["phases"])
        self.assertEqual(caps["baseline_peers"], ["enas"])


class AmoebanetMnasnetRunnerModuleTest(SimpleTestCase):
    def test_load_amoebanet_runner_module(self):
        from nas.algorithms.registry import load_runner_module

        algo = SimpleNamespace(code="amoebanet", entry="nas.algorithms.amoebanet.runner")
        mod = load_runner_module(algo)
        self.assertTrue(hasattr(mod, "run"))
        self.assertTrue(hasattr(mod, "run_retrain"))
        self.assertTrue(hasattr(mod, "render_artifacts"))

    def test_load_mnasnet_runner_module(self):
        from nas.algorithms.registry import load_runner_module

        algo = SimpleNamespace(code="mnasnet", entry="nas.algorithms.mnasnet.runner")
        mod = load_runner_module(algo)
        self.assertTrue(hasattr(mod, "run"))
        self.assertTrue(hasattr(mod, "run_retrain"))
        self.assertTrue(hasattr(mod, "render_artifacts"))

    def test_registry_lists_amoebanet_mnasnet(self):
        from nas.algorithms.registry import list_registered_algorithms

        codes = list_registered_algorithms()
        self.assertIn("amoebanet", codes)
        self.assertIn("mnasnet", codes)
