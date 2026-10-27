# -*- coding: utf-8 -*-
"""ENAS / NASNet 算法单元测试"""
from types import SimpleNamespace

from django.test import SimpleTestCase

from nas.algorithms.capabilities import (
    ENAS_CAPABILITIES,
    NASNET_CAPABILITIES,
    normalize_capabilities,
    resolve_search_total_steps,
)
from nas.algorithms.darts.genotypes import genotype_to_dict
from nas.algorithms.rl_nas.controller import MicroController, SEARCH_OPS


class RlNasControllerTest(SimpleTestCase):
    def test_sample_genotype_shape(self):
        import torch

        controller = MicroController(steps=4, multiplier=4)
        genotype, log_prob = controller.sample(torch.device("cpu"))
        self.assertEqual(len(genotype.normal), 8)
        self.assertEqual(len(genotype.reduce), 8)
        self.assertEqual(len(genotype.normal_concat), 4)
        for op, src in genotype.normal:
            self.assertIn(op, SEARCH_OPS)
            self.assertGreaterEqual(src, 0)
        self.assertTrue(log_prob.requires_grad or log_prob.grad_fn is not None)

    def test_policy_loss_scalar(self):
        import torch

        controller = MicroController(steps=4, multiplier=4)
        _, log_prob = controller.sample(torch.device("cpu"))
        loss = controller.policy_loss(log_prob, reward=50.0, baseline=40.0)
        self.assertEqual(loss.dim(), 0)

    def test_genotype_json_serializable(self):
        import torch

        controller = MicroController(steps=4, multiplier=4)
        genotype, _ = controller.sample(torch.device("cpu"))
        data = genotype_to_dict(genotype)
        self.assertIn("normal", data)
        self.assertIn("reduce", data)


class EnasCapabilitiesTest(SimpleTestCase):
    def test_enas_search_total_steps(self):
        class Algo:
            code = "enas"
            capabilities = ENAS_CAPABILITIES
            default_params = {"warmup_epochs": 2, "controller_steps": 20}

        self.assertEqual(
            resolve_search_total_steps(Algo(), {"warmup_epochs": 1, "controller_steps": 5}),
            6,
        )
        self.assertEqual(resolve_search_total_steps(Algo(), {}), 22)

    def test_enas_capabilities_shape(self):
        caps = normalize_capabilities(ENAS_CAPABILITIES)
        self.assertIn("retrain", caps["phases"])
        self.assertIn("arch_viz", caps["features"])
        self.assertEqual(caps["baseline_peers"], ["nasnet"])


class NasnetCapabilitiesTest(SimpleTestCase):
    def test_nasnet_search_total_steps(self):
        class Algo:
            code = "nasnet"
            capabilities = NASNET_CAPABILITIES
            default_params = {"num_episodes": 20}

        self.assertEqual(resolve_search_total_steps(Algo(), {"num_episodes": 12}), 12)
        self.assertEqual(resolve_search_total_steps(Algo(), {}), 20)

    def test_nasnet_capabilities_shape(self):
        caps = normalize_capabilities(NASNET_CAPABILITIES)
        self.assertIn("retrain", caps["phases"])
        self.assertEqual(caps["baseline_peers"], ["enas"])


class EnasNasnetRunnerModuleTest(SimpleTestCase):
    def test_load_enas_runner_module(self):
        from nas.algorithms.registry import load_runner_module

        algo = SimpleNamespace(code="enas", entry="nas.algorithms.enas.runner")
        mod = load_runner_module(algo)
        self.assertTrue(hasattr(mod, "run"))
        self.assertTrue(hasattr(mod, "run_retrain"))
        self.assertTrue(hasattr(mod, "render_artifacts"))

    def test_load_nasnet_runner_module(self):
        from nas.algorithms.registry import load_runner_module

        algo = SimpleNamespace(code="nasnet", entry="nas.algorithms.nasnet.runner")
        mod = load_runner_module(algo)
        self.assertTrue(hasattr(mod, "run"))
        self.assertTrue(hasattr(mod, "run_retrain"))
        self.assertTrue(hasattr(mod, "render_artifacts"))

    def test_registry_lists_enas_nasnet(self):
        from nas.algorithms.registry import list_registered_algorithms

        codes = list_registered_algorithms()
        self.assertIn("enas", codes)
        self.assertIn("nasnet", codes)
