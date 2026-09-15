# -*- coding: utf-8 -*-
"""snas 算法单元测试(脚手架)"""
from django.test import SimpleTestCase

from nas.algorithms.capabilities import normalize_capabilities


class SnasCapabilitiesTest(SimpleTestCase):
    def test_default_capabilities_shape(self):
        caps = normalize_capabilities({
            "phases": ["search"],
            "features": ["training_curves"],
        })
        self.assertIn("search", caps["phases"])
        self.assertIn("training_curves", caps["features"])
