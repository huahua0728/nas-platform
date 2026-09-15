# -*- coding: utf-8 -*-
"""RE 算法单元测试"""
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase

from nas.algorithms.capabilities import RE_CAPABILITIES, normalize_capabilities, resolve_search_total_steps
from nas.algorithms.darts.genotypes import DARTS_V1
from nas.algorithms.re.genotype_utils import mutate_genotype


class ReCapabilitiesTest(SimpleTestCase):
    def test_default_capabilities_shape(self):
        caps = normalize_capabilities(RE_CAPABILITIES)
        self.assertIn("search", caps["phases"])
        self.assertIn("retrain", caps["phases"])
        self.assertIn("arch_viz", caps["features"])
        self.assertIn("sample_metrics", caps["features"])

    def test_re_search_total_steps(self):
        class Algo:
            code = "re"
            capabilities = RE_CAPABILITIES
            default_params = {"warmup_epochs": 2, "population_size": 8, "num_cycles": 20}

        self.assertEqual(
            resolve_search_total_steps(Algo(), {"warmup_epochs": 1, "population_size": 4, "num_cycles": 5}),
            10,
        )
        self.assertEqual(resolve_search_total_steps(Algo(), {}), 30)


class ReGenotypeTest(SimpleTestCase):
    def test_mutate_genotype_changes_structure(self):
        import numpy as np

        rng = np.random.default_rng(42)
        child = mutate_genotype(DARTS_V1, rng)
        self.assertNotEqual(str(child), str(DARTS_V1))
        self.assertEqual(len(child.normal), len(DARTS_V1.normal))
        self.assertEqual(len(child.reduce), len(DARTS_V1.reduce))


class ReRunnerModuleTest(SimpleTestCase):
    def test_load_re_runner_module(self):
        from nas.algorithms.registry import load_runner_module

        algo = SimpleNamespace(code="re", entry="nas.algorithms.re.runner")
        mod = load_runner_module(algo)
        self.assertTrue(hasattr(mod, "run"))
        self.assertTrue(hasattr(mod, "run_retrain"))
        self.assertTrue(hasattr(mod, "render_artifacts"))
