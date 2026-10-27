# -*- coding: utf-8 -*-
"""
NAS算法平台单元测试
覆盖: 任务参数校验 / 算法-数据集兼容性校验 / 基因型解析 / 架构图渲染
均为纯逻辑测试, 不依赖数据库, 使用 SimpleTestCase 提速。
运行: python manage.py test nas
"""
import os
import tempfile
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase

from nas.validation import validate_params, validate_compatibility
from nas.algorithms.darts.genotypes import DARTS_V1, dict_to_genotype, genotype_to_dict
from nas.algorithms.darts.visualize import render_genotype_image


class HumanizeErrorTest(SimpleTestCase):
    def test_cuda_oom(self):
        from nas.errors import humanize_error_msg

        msg = humanize_error_msg("RuntimeError: CUDA out of memory. Tried to allocate 2.00 GiB")
        self.assertIn("显存不足", msg)

    def test_empty_passthrough(self):
        from nas.errors import humanize_error_msg

        self.assertEqual(humanize_error_msg(""), "")


class EnvSnapshotTest(SimpleTestCase):
    def test_capture_has_python(self):
        from nas.reproducibility import capture_env_snapshot

        snap = capture_env_snapshot(phase="search")
        self.assertIn("python", snap)
        self.assertEqual(snap["phase"], "search")


class PlatformHealthTest(SimpleTestCase):
    def test_health_keys(self):
        from nas.services import get_platform_health

        data = get_platform_health()
        for key in ("redis", "pytorch", "disk_free_gb", "celery_worker_cmd"):
            self.assertIn(key, data)


class ExportReproTest(SimpleTestCase):
    def test_reproduce_script_contains_task_id(self):
        from nas.reproducibility import build_reproduce_script

        script = build_reproduce_script(42, "darts")
        self.assertIn("42", script)
        self.assertIn("darts", script)
        self.assertIn("epochs", script)

    def test_reproduce_script_rsps_steps(self):
        from nas.reproducibility import build_reproduce_script

        script = build_reproduce_script(
            7,
            "rsps",
            search_steps="warmup_plus_samples",
            search_steps_fields=["warmup_epochs", "num_samples"],
            search_params={"warmup_epochs": 2, "num_samples": 8},
        )
        self.assertIn("warmup_epochs", script)
        self.assertIn("num_samples", script)
        self.assertIn("总步数 = 10", script)

    def test_reproduce_script_unknown_algorithm_default(self):
        from nas.reproducibility import build_reproduce_script

        script = build_reproduce_script(1)
        self.assertIn("算法: unknown", script)


class WorkerStatusTest(SimpleTestCase):
    """get_worker_status: 返回结构完整, 不因探测失败抛错"""

    def test_status_payload_keys(self):
        from nas.services import get_worker_status

        data = get_worker_status()
        for key in ("redis", "mode", "worker_online", "worker_count", "queued", "pending", "running", "hint", "level"):
            self.assertIn(key, data)
        self.assertIn(data["mode"], ("celery", "thread"))
        self.assertIn(data["level"], ("success", "warning", "info"))


class ValidateParamsTest(SimpleTestCase):
    """validate_params: 依据 params_schema 校验提交参数"""

    def setUp(self):
        self.schema = {
            "init_channels": {"label": "初始通道数", "type": "number", "min": 1, "max": 64},
            "use_amp": {"label": "混合精度", "type": "boolean"},
            "opt": {"label": "优化器", "type": "select", "options": ["sgd", "adam"]},
        }

    def test_valid_params_pass(self):
        params = {"init_channels": 16, "use_amp": True, "opt": "sgd"}
        self.assertEqual(validate_params(self.schema, params), [])

    def test_number_below_min(self):
        errors = validate_params(self.schema, {"init_channels": 0})
        self.assertTrue(any("不能小于" in e for e in errors))

    def test_number_above_max(self):
        errors = validate_params(self.schema, {"init_channels": 999})
        self.assertTrue(any("不能大于" in e for e in errors))

    def test_number_non_numeric(self):
        errors = validate_params(self.schema, {"init_channels": "abc"})
        self.assertTrue(any("必须是数值" in e for e in errors))

    def test_number_accepts_numeric_string(self):
        # 字符串数值应被接受(前端常以字符串传值)
        self.assertEqual(validate_params(self.schema, {"init_channels": "16"}), [])

    def test_bool_not_treated_as_number(self):
        # 布尔值不应被当作数值通过 number 校验
        errors = validate_params(self.schema, {"init_channels": True})
        self.assertTrue(any("必须是数值" in e for e in errors))

    def test_boolean_type_check(self):
        errors = validate_params(self.schema, {"use_amp": "yes"})
        self.assertTrue(any("必须是布尔值" in e for e in errors))

    def test_select_invalid_option(self):
        errors = validate_params(self.schema, {"opt": "rmsprop"})
        self.assertTrue(any("之一" in e for e in errors))

    def test_missing_or_empty_value_skipped(self):
        # 未提交/空值交由默认值补全逻辑, 校验本身不报错
        self.assertEqual(validate_params(self.schema, {"init_channels": None}), [])
        self.assertEqual(validate_params(self.schema, {}), [])

    def test_empty_schema_and_params(self):
        self.assertEqual(validate_params(None, None), [])
        self.assertEqual(validate_params({}, {"foo": 1}), [])


class ResolveDeviceTest(SimpleTestCase):
    """_resolve_device: 计算设备参数解析(auto/cuda/mps/cpu)"""

    def test_cpu_always_available(self):
        import torch

        from nas.algorithms.darts.train import _resolve_device

        self.assertEqual(_resolve_device({"device": "cpu"}), torch.device("cpu"))
        self.assertEqual(_resolve_device({"device": "CPU"}), torch.device("cpu"))

    def test_auto_returns_valid_device(self):
        from nas.algorithms.darts.train import _resolve_device

        device = _resolve_device({})
        self.assertIn(device.type, ("cuda", "mps", "cpu"))

    def test_invalid_choice_raises(self):
        from nas.algorithms.darts.train import _resolve_device

        with self.assertRaises(ValueError):
            _resolve_device({"device": "tpu"})

    def test_unavailable_device_raises(self):
        # 显式指定不可用设备应报错(避免静默降级), 可用时跳过对应断言
        import torch

        from nas.algorithms.darts.train import _resolve_device

        if not torch.cuda.is_available():
            with self.assertRaises(ValueError):
                _resolve_device({"device": "cuda"})
        mps = getattr(torch.backends, "mps", None)
        if not (mps and mps.is_available()):
            with self.assertRaises(ValueError):
                _resolve_device({"device": "mps"})


class ArchitectStepTest(SimpleTestCase):
    """Architect.step: 一阶/二阶架构更新(含极小层数时未使用alpha的补零回归)"""

    def _build(self, layers):
        import torch
        import torch.nn as nn

        from nas.algorithms.darts.architect import Architect
        from nas.algorithms.darts.ops import Network

        torch.manual_seed(0)
        model = Network(4, 10, layers, nn.CrossEntropyLoss(), in_channels=1)
        architect = Architect(model, {}, torch.device("cpu"))
        optimizer = torch.optim.SGD(model.parameters(), 0.025)
        x = torch.randn(2, 1, 8, 8)
        y = torch.randint(0, 10, (2,))
        return architect, optimizer, x, y

    def test_second_order_small_layers_no_crash(self):
        # layers=2 时所有细胞均为reduce, alphas_normal不在计算图, 历史版本此处崩溃
        architect, optimizer, x, y = self._build(layers=2)
        architect.step(x, y, x, y, 0.025, optimizer, unrolled=True)

    def test_first_order_small_layers_no_crash(self):
        architect, optimizer, x, y = self._build(layers=2)
        architect.step(x, y, x, y, 0.025, optimizer, unrolled=False)

    def test_second_order_normal_layers(self):
        architect, optimizer, x, y = self._build(layers=4)
        architect.step(x, y, x, y, 0.025, optimizer, unrolled=True)


class ValidateCompatibilityTest(SimpleTestCase):
    """validate_compatibility: 算法 supported_task_types 与数据集 task_type 对齐"""

    def test_empty_supported_types_passes(self):
        algo = SimpleNamespace(name="DARTS", supported_task_types=[])
        dataset = SimpleNamespace(name="MNIST", task_type="detection")
        self.assertEqual(validate_compatibility(algo, dataset), "")

    def test_matching_task_type_passes(self):
        algo = SimpleNamespace(name="DARTS", supported_task_types=["classification"])
        dataset = SimpleNamespace(name="MNIST", task_type="classification")
        self.assertEqual(validate_compatibility(algo, dataset), "")

    def test_mismatch_returns_error(self):
        algo = SimpleNamespace(name="DARTS", supported_task_types=["classification"])
        dataset = SimpleNamespace(name="CustomDet", task_type="detection")
        err = validate_compatibility(algo, dataset)
        self.assertIn("不支持", err)
        self.assertIn("detection", err)
        self.assertIn("classification", err)


class GenotypeParseTest(SimpleTestCase):
    """genotype_to_dict: 基因型转可JSON序列化结构"""

    def test_structure_and_roundtrip(self):
        d = genotype_to_dict(DARTS_V1)
        self.assertEqual(set(d.keys()), {"normal", "normal_concat", "reduce", "reduce_concat"})
        # 每个细胞 4 个中间节点 * 2 条入边 = 8 条边
        self.assertEqual(len(d["normal"]), 8)
        self.assertEqual(len(d["reduce"]), 8)
        # 每条边含 op 与 from 两个键
        for edge in d["normal"] + d["reduce"]:
            self.assertIn("op", edge)
            self.assertIn("from", edge)
        self.assertEqual(d["normal_concat"], [2, 3, 4, 5])

    def test_ops_are_known_primitives(self):
        from nas.algorithms.darts.genotypes import PRIMITIVES

        d = genotype_to_dict(DARTS_V1)
        for edge in d["normal"] + d["reduce"]:
            self.assertIn(edge["op"], PRIMITIVES)

    def test_dict_roundtrip(self):
        # dict_to_genotype 是 genotype_to_dict 的逆操作(重训评估依赖此还原架构)
        self.assertEqual(dict_to_genotype(genotype_to_dict(DARTS_V1)), DARTS_V1)

    def test_parse_alpha_matches_network_genotype(self):
        import torch
        import torch.nn as nn

        from nas.algorithms.darts.genotypes import alphas_to_genotype
        from nas.algorithms.darts.ops import Network

        torch.manual_seed(0)
        model = Network(4, 10, 4, nn.CrossEntropyLoss(), in_channels=1)
        with torch.no_grad():
            normal = torch.softmax(model.alphas_normal, dim=-1).cpu().numpy()
            reduce_ = torch.softmax(model.alphas_reduce, dim=-1).cpu().numpy()
        self.assertEqual(alphas_to_genotype(normal, reduce_), model.genotype())

    def test_dict_to_genotype_empty_raises(self):
        with self.assertRaises(ValueError):
            dict_to_genotype({})
        with self.assertRaises(ValueError):
            dict_to_genotype(None)


class RenderArchImageTest(SimpleTestCase):
    """render_genotype_image: 基因型渲染为PNG"""

    def test_render_creates_png(self):
        genotype = genotype_to_dict(DARTS_V1)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "arch.png")
            render_genotype_image(genotype, path)
            self.assertTrue(os.path.exists(path))
            self.assertGreater(os.path.getsize(path), 0)
            # 校验是合法PNG(魔数)
            with open(path, "rb") as f:
                self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")

    def test_empty_genotype_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                render_genotype_image({}, os.path.join(tmp, "x.png"))
            with self.assertRaises(ValueError):
                render_genotype_image(None, os.path.join(tmp, "y.png"))


class AlphaSnapshotTest(SimpleTestCase):
    """_alpha_snapshot: 每轮架构参数快照(供前端热力图), 校验结构与概率归一"""

    def test_snapshot_structure(self):
        import torch
        import torch.nn as nn

        from nas.algorithms.darts.genotypes import PRIMITIVES
        from nas.algorithms.darts.ops import Network
        from nas.algorithms.darts.train import _alpha_snapshot

        torch.manual_seed(0)
        model = Network(4, 10, 4, nn.CrossEntropyLoss(), in_channels=1)
        snap = _alpha_snapshot(model)

        self.assertEqual(snap["ops"], list(PRIMITIVES))
        self.assertEqual(len(snap["genotype"]["normal"]), 8)
        self.assertEqual(len(snap["genotype"]["reduce"]), 8)
        for cell in ("normal", "reduce"):
            matrix = snap[cell]
            # steps=4 时每条细胞 2+3+4+5=14 条边, 每边 8 个候选算子
            self.assertEqual(len(matrix), 14)
            for row in matrix:
                self.assertEqual(len(row), 8)
                # softmax后每行概率和为1(四舍五入到4位允许微小误差)
                self.assertAlmostEqual(sum(row), 1.0, places=3)

    def test_snapshot_detached_from_graph(self):
        # 快照应为纯数值, 不携带梯度(避免JSON序列化失败与计算图泄漏)
        import torch
        import torch.nn as nn

        from nas.algorithms.darts.ops import Network
        from nas.algorithms.darts.train import _alpha_snapshot

        model = Network(4, 10, 4, nn.CrossEntropyLoss(), in_channels=1)
        snap = _alpha_snapshot(model)
        self.assertIsInstance(snap["normal"][0][0], float)


class EvalModelTest(SimpleTestCase):
    """NetworkCNN派生评估网络: 按genotype构建固定网络并前向, 覆盖辅助头两种分支"""

    def _build(self, auxiliary, in_channels, in_size):
        import torch

        from nas.algorithms.darts.eval_model import NetworkCNN

        torch.manual_seed(0)
        model = NetworkCNN(
            4, 10, layers=6, auxiliary=auxiliary, genotype=DARTS_V1,
            in_channels=in_channels, drop_path_prob=0.2, in_size=in_size,
        )
        return model

    def test_forward_cifar_like_with_aux(self):
        # 32x32输入: 辅助头位于8x8特征图, 走论文标准结构分支
        import torch

        model = self._build(auxiliary=True, in_channels=3, in_size=32)
        model.train()
        logits, logits_aux = model(torch.randn(2, 3, 32, 32))
        self.assertEqual(tuple(logits.shape), (2, 10))
        self.assertEqual(tuple(logits_aux.shape), (2, 10))

    def test_forward_small_input_simple_aux(self):
        # 28x28输入: 2/3深度处特征图仅7x7(<8), 辅助头退化为全局池化分支
        import torch

        model = self._build(auxiliary=True, in_channels=1, in_size=28)
        model.train()
        logits, logits_aux = model(torch.randn(2, 1, 28, 28))
        self.assertEqual(tuple(logits.shape), (2, 10))
        self.assertEqual(tuple(logits_aux.shape), (2, 10))

    def test_no_auxiliary_returns_none(self):
        import torch

        model = self._build(auxiliary=False, in_channels=3, in_size=32)
        model.train()
        logits, logits_aux = model(torch.randn(2, 3, 32, 32))
        self.assertEqual(tuple(logits.shape), (2, 10))
        self.assertIsNone(logits_aux)

    def test_eval_mode_no_aux_output(self):
        # 推理时辅助头不参与计算
        import torch

        model = self._build(auxiliary=True, in_channels=3, in_size=32)
        model.eval()
        with torch.no_grad():
            logits, logits_aux = model(torch.randn(2, 3, 32, 32))
        self.assertEqual(tuple(logits.shape), (2, 10))
        self.assertIsNone(logits_aux)


class ArchStatsTest(SimpleTestCase):
    """派生网络参数量/FLOPs: 搜索与重训回写 NasResult 的口径"""

    def test_count_flops_matches_conv_formula(self):
        import torch.nn as nn

        from nas.algorithms.darts.utils import count_flops_m

        conv = nn.Conv2d(3, 8, 3, padding=1, bias=False)
        flops_m = count_flops_m(conv, (3, 4, 4))
        # 2 * N * Cout * H * W * Cin * Kh * Kw
        expected = 2 * 1 * 8 * 4 * 4 * 3 * 3 * 3 / 1e6
        self.assertAlmostEqual(flops_m, expected, places=6)

    def test_exclude_auxiliary_head_params(self):
        import torch.nn as nn

        from nas.algorithms.darts.utils import count_parameters_m

        class Dummy(nn.Module):
            def __init__(self):
                super().__init__()
                self.stem = nn.Linear(4, 4)
                self.auxiliary_head = nn.Linear(4, 10)

        model = Dummy()
        all_m = count_parameters_m(model)
        arch_m = count_parameters_m(model, exclude_prefixes=("auxiliary_head",))
        self.assertGreater(all_m, arch_m)
        self.assertAlmostEqual(arch_m, count_parameters_m(model.stem), places=6)

    def test_measure_derived_network_returns_both(self):
        from nas.algorithms.darts.eval_model import measure_derived_network

        stats = measure_derived_network(
            DARTS_V1,
            init_channels=4,
            layers=4,
            num_classes=10,
            in_channels=1,
            in_size=28,
        )
        self.assertGreater(stats["params_m"], 0)
        self.assertGreater(stats["flops_m"], 0)

    def test_derived_params_less_than_supernet(self):
        # 超网每条边混合全部算子, 派生网络只保留离散边, 参数量应更小
        import torch.nn as nn

        from nas.algorithms.darts.eval_model import measure_derived_network
        from nas.algorithms.darts.ops import Network
        from nas.algorithms.darts.utils import count_parameters_m

        supernet = Network(4, 10, 4, nn.CrossEntropyLoss(), in_channels=1)
        derived = measure_derived_network(
            supernet.genotype(),
            init_channels=4,
            layers=4,
            num_classes=10,
            in_channels=1,
            in_size=28,
        )
        self.assertLess(derived["params_m"], round(count_parameters_m(supernet), 2))


class CapabilitiesTest(SimpleTestCase):
    def test_normalize_defaults(self):
        from nas.algorithms.capabilities import normalize_capabilities

        caps = normalize_capabilities(None)
        self.assertIn("search", caps["phases"])
        self.assertIn("training_curves", caps["features"])

    def test_has_search_result_generic(self):
        from nas.algorithms.capabilities import has_search_result

        self.assertFalse(has_search_result(None))
        self.assertTrue(has_search_result(SimpleNamespace(genotype={"a": 1})))
        self.assertTrue(has_search_result(SimpleNamespace(result_payload={"x": 1})))
        self.assertTrue(has_search_result(SimpleNamespace(result_summary="done")))

    def test_algorithm_supports_phase(self):
        from nas.algorithms.capabilities import algorithm_supports_phase

        algo = SimpleNamespace(capabilities={"phases": ["search", "retrain"]})
        self.assertTrue(algorithm_supports_phase(algo, "retrain"))
        self.assertFalse(algorithm_supports_phase(algo, "finetune"))

    def test_effective_capabilities_darts_without_db_config(self):
        from nas.algorithms.capabilities import get_effective_capabilities

        algo = SimpleNamespace(code="darts", capabilities={}, entry="nas.algorithms.darts.runner")
        caps = get_effective_capabilities(algo)
        self.assertIn("retrain", caps["phases"])
        self.assertIn("arch_viz", caps["features"])

    def test_effective_capabilities_inferred_from_runner(self):
        from nas.algorithms.capabilities import get_effective_capabilities

        algo = SimpleNamespace(code="custom", capabilities={}, entry="nas.algorithms.darts.runner")
        caps = get_effective_capabilities(algo)
        self.assertIn("retrain", caps["phases"])
        self.assertIn("arch_viz", caps["features"])

    def test_effective_capabilities_rsps_inferred(self):
        from nas.algorithms.capabilities import get_effective_capabilities

        algo = SimpleNamespace(code="rsps", capabilities={}, entry="nas.algorithms.rsps.runner")
        caps = get_effective_capabilities(algo)
        self.assertIn("retrain", caps["phases"])
        self.assertIn("arch_viz", caps["features"])
        self.assertIn("presets", caps["features"])

    def test_effective_capabilities_rsps_has_presets(self):
        from nas.algorithms.capabilities import get_effective_capabilities

        algo = SimpleNamespace(code="rsps", capabilities={}, entry="nas.algorithms.rsps.runner")
        caps = get_effective_capabilities(algo)
        self.assertEqual(caps["presets"], ["quick", "demo", "paper"])

    def test_effective_capabilities_rsps_search_steps(self):
        from nas.algorithms.capabilities import get_effective_capabilities, resolve_search_total_steps

        algo = SimpleNamespace(code="rsps", capabilities={}, entry="nas.algorithms.rsps.runner")
        caps = get_effective_capabilities(algo)
        self.assertEqual(caps["search_steps"], "warmup_plus_samples")
        self.assertIn("sample_metrics", caps["features"])
        self.assertEqual(
            resolve_search_total_steps(algo, {"warmup_epochs": 3, "num_samples": 10}),
            13,
        )

    def test_effective_capabilities_db_partial_merges_template(self):
        from nas.algorithms.capabilities import get_effective_capabilities

        algo = SimpleNamespace(
            code="rsps",
            capabilities={"phases": ["search", "retrain"], "presets": ["quick", "demo", "paper"]},
            entry="nas.algorithms.rsps.runner",
        )
        caps = get_effective_capabilities(algo)
        self.assertEqual(caps["search_steps"], "warmup_plus_samples")
        self.assertIn("sample_metrics", caps["features"])

    def test_baseline_peers_from_template(self):
        from nas.algorithms.capabilities import get_effective_capabilities, resolve_baseline_peer_code

        darts = SimpleNamespace(code="darts", capabilities={}, entry="nas.algorithms.darts.runner")
        rsps = SimpleNamespace(code="rsps", capabilities={}, entry="nas.algorithms.rsps.runner")
        self.assertEqual(get_effective_capabilities(darts)["baseline_peers"], ["rsps"])
        self.assertEqual(get_effective_capabilities(rsps)["baseline_peers"], ["darts"])
        self.assertEqual(resolve_baseline_peer_code(darts), "rsps")
        self.assertEqual(resolve_baseline_peer_code(rsps), "darts")

    def test_baseline_peer_none_without_config(self):
        from nas.algorithms.capabilities import resolve_baseline_peer_code

        algo = SimpleNamespace(code="custom", capabilities={}, entry="nas.algorithms.darts.runner")
        self.assertIsNone(resolve_baseline_peer_code(algo))

    def test_search_steps_fields_in_capabilities(self):
        from nas.algorithms.capabilities import get_effective_capabilities

        darts = SimpleNamespace(code="darts", capabilities={}, entry="nas.algorithms.darts.runner")
        rsps = SimpleNamespace(code="rsps", capabilities={}, entry="nas.algorithms.rsps.runner")
        self.assertEqual(get_effective_capabilities(darts)["search_steps_fields"], ["epochs"])
        self.assertEqual(
            get_effective_capabilities(rsps)["search_steps_fields"],
            ["warmup_epochs", "num_samples"],
        )

    def test_resolve_search_steps_uses_default_params(self):
        from nas.algorithms.capabilities import resolve_search_total_steps

        algo = SimpleNamespace(
            code="rsps",
            capabilities={},
            default_params={"warmup_epochs": 3, "num_samples": 5},
            entry="nas.algorithms.rsps.runner",
        )
        self.assertEqual(resolve_search_total_steps(algo, {}), 8)


class RegistryTest(SimpleTestCase):
    def test_resolve_entry_first(self):
        from nas.algorithms.registry import resolve_runner_module

        algo = SimpleNamespace(code="darts", entry="nas.algorithms.darts.runner")
        self.assertEqual(resolve_runner_module(algo), "nas.algorithms.darts.runner")

    def test_resolve_fallback_dict(self):
        from nas.algorithms.registry import resolve_runner_module

        algo = SimpleNamespace(code="darts", entry="")
        self.assertEqual(resolve_runner_module(algo), "nas.algorithms.darts.runner")

    def test_load_runner_module(self):
        from nas.algorithms.registry import load_runner_module

        algo = SimpleNamespace(code="darts", entry="nas.algorithms.darts.runner")
        mod = load_runner_module(algo)
        self.assertTrue(hasattr(mod, "run"))
        self.assertTrue(hasattr(mod, "render_artifacts"))

    def test_load_rsps_runner_module(self):
        from nas.algorithms.registry import load_runner_module

        algo = SimpleNamespace(code="rsps", entry="nas.algorithms.rsps.runner")
        mod = load_runner_module(algo)
        self.assertTrue(hasattr(mod, "run"))
        self.assertTrue(hasattr(mod, "run_retrain"))
        self.assertTrue(hasattr(mod, "render_artifacts"))

    def test_load_snas_runner_module(self):
        from nas.algorithms.registry import load_runner_module

        algo = SimpleNamespace(code="snas", entry="nas.algorithms.snas.runner")
        mod = load_runner_module(algo)
        self.assertTrue(hasattr(mod, "run"))
        self.assertTrue(hasattr(mod, "run_retrain"))
        self.assertTrue(hasattr(mod, "render_artifacts"))

    def test_load_re_runner_module(self):
        from nas.algorithms.registry import load_runner_module

        algo = SimpleNamespace(code="re", entry="nas.algorithms.re.runner")
        mod = load_runner_module(algo)
        self.assertTrue(hasattr(mod, "run"))
        self.assertTrue(hasattr(mod, "run_retrain"))
        self.assertTrue(hasattr(mod, "render_artifacts"))


class SnasNetworkTest(SimpleTestCase):
    def test_gumbel_softmax_shape(self):
        import torch

        from nas.algorithms.snas.network import gumbel_softmax

        logits = torch.randn(4, 8)
        weights = gumbel_softmax(logits, tau=1.0, hard=True)
        self.assertEqual(weights.shape, logits.shape)
        self.assertAlmostEqual(weights.sum(dim=-1).mean().item(), 1.0, places=4)

    def test_temperature_schedule(self):
        from nas.algorithms.snas.search import _temperature_for_epoch

        self.assertAlmostEqual(_temperature_for_epoch(1, 10, 1.0, 0.1), 1.0)
        self.assertAlmostEqual(_temperature_for_epoch(10, 10, 1.0, 0.1), 0.1)


class RspsGenotypeTest(SimpleTestCase):
    def test_sample_random_genotype_shape(self):
        import numpy as np

        from nas.algorithms.rsps.genotype_utils import sample_random_genotype

        rng = np.random.default_rng(0)
        gt = sample_random_genotype(rng=rng)
        self.assertEqual(len(gt.normal), 8)
        self.assertEqual(len(gt.reduce), 8)
        for op, src in gt.normal:
            self.assertNotEqual(op, "none")
            self.assertGreaterEqual(src, 0)

    def test_gene_to_weight_matrix_one_hot(self):
        from nas.algorithms.darts.genotypes import DARTS_V1
        from nas.algorithms.rsps.genotype_utils import gene_to_weight_matrix

        mat = gene_to_weight_matrix(DARTS_V1.normal, steps=4)
        self.assertEqual(tuple(mat.shape), (14, 8))
        row_sums = mat.sum(dim=1)
        used_rows = (row_sums > 0).sum().item()
        self.assertEqual(used_rows, 8)

    def test_forward_with_genotype_runs(self):
        import torch
        import torch.nn as nn

        from nas.algorithms.darts.genotypes import DARTS_V1
        from nas.algorithms.darts.ops import Network
        from nas.algorithms.rsps.genotype_utils import forward_with_genotype

        model = Network(4, 10, 4, nn.CrossEntropyLoss(), in_channels=1)
        x = torch.randn(2, 1, 28, 28)
        logits = forward_with_genotype(model, x, DARTS_V1)
        self.assertEqual(tuple(logits.shape), (2, 10))


class ResolveSearchEpochsTest(SimpleTestCase):
    def test_warmup_plus_samples_total_epochs(self):
        from nas.validation import resolve_search_total_epochs

        algo = SimpleNamespace(
            code="rsps",
            capabilities={"search_steps": "warmup_plus_samples"},
        )
        self.assertEqual(
            resolve_search_total_epochs(algo, {"warmup_epochs": 3, "num_samples": 10}),
            13,
        )

    def test_darts_total_epochs(self):
        from nas.validation import resolve_search_total_epochs

        algo = SimpleNamespace(code="darts", capabilities={"search_steps": "epochs"})
        self.assertEqual(resolve_search_total_epochs(algo, {"epochs": 50}), 50)


class ExecuteDispatchTest(SimpleTestCase):
    def test_execute_unknown_entry_marks_failed(self):
        from unittest.mock import patch

        from nas.algorithms import execute

        task = SimpleNamespace(
            id=1, status="pending", current_phase="search",
            algorithm=SimpleNamespace(code="missing", entry=""),
        )
        with patch("nas.algorithms.NasTask") as mock_task_model:
            mock_task_model.objects.select_related.return_value.get.return_value = task
            execute(1)
            mock_task_model.objects.filter.assert_called()

    def test_execute_retrain_without_capability(self):
        from unittest.mock import patch

        from nas.algorithms import execute

        task = SimpleNamespace(
            id=2, status="pending", current_phase="retrain",
            algorithm=SimpleNamespace(code="x", entry="nas.algorithms.darts.runner", capabilities={"phases": ["search"]}),
        )
        with patch("nas.algorithms.NasTask") as mock_task_model:
            mock_task_model.objects.select_related.return_value.get.return_value = task
            execute(2)
            update_call = mock_task_model.objects.filter.return_value.update
            self.assertTrue(update_call.called)


class DartsSearchIntegrationTest(TestCase):
    """真实 PyTorch 训练: DARTS run_search CPU 最小配置(MNIST, max_batches=2)"""

    def test_run_search_cpu_minimal(self):
        try:
            import torch
        except ImportError:
            self.skipTest("torch 未安装")

        from nas.models import NasDataset
        from nas.algorithms.darts.train import run_search

        dataset = NasDataset.objects.filter(code="mnist").first()
        self.assertIsNotNone(dataset, "缺少 mnist 数据集记录, 请先 migrate")

        task = SimpleNamespace(dataset=dataset)
        params = {
            "epochs": 2,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 2,
            "first_order": True,
            "device": "cpu",
            "seed": 42,
        }

        class _Callbacks:
            def __init__(self):
                self.epochs = []

            def is_cancelled(self):
                return False

            def on_epoch(self, epoch, metrics):
                self.epochs.append((epoch, metrics))

            def on_epoch_start(self, epoch):
                pass

            def heartbeat(self, msg=None):
                pass

            def log(self, *args):
                pass

        callbacks = _Callbacks()
        result = run_search(task, params, callbacks)

        self.assertIn("genotype", result)
        self.assertIsNotNone(result["best_acc"])
        self.assertEqual(len(callbacks.epochs), 2)
        for _, metrics in callbacks.epochs:
            alphas = (metrics.get("extra") or {}).get("alphas") or {}
            self.assertIn("normal", alphas)
            self.assertIn("genotype", alphas)

    def test_run_search_accepts_string_max_batches(self):
        try:
            import torch
        except ImportError:
            self.skipTest("torch 未安装")

        from nas.models import NasDataset
        from nas.algorithms.darts.train import run_search

        dataset = NasDataset.objects.filter(code="mnist").first()
        self.assertIsNotNone(dataset, "缺少 mnist 数据集记录, 请先 migrate")

        task = SimpleNamespace(dataset=dataset)
        params = {
            "epochs": 1,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": "2",
            "first_order": True,
            "device": "cpu",
            "seed": 42,
        }

        class _Callbacks:
            def is_cancelled(self):
                return False

            def on_epoch(self, epoch, metrics):
                pass

            def on_epoch_start(self, epoch):
                pass

            def heartbeat(self, msg=None):
                pass

            def log(self, *args):
                pass

        result = run_search(task, params, _Callbacks())
        self.assertIn("genotype", result)


class ReSearchIntegrationTest(TestCase):
    """真实 PyTorch 训练: RE run_search CPU 最小配置(MNIST)"""

    def test_run_search_cpu_minimal(self):
        try:
            import torch
        except ImportError:
            self.skipTest("torch 未安装")

        from nas.models import NasDataset
        from nas.algorithms.re.search import run_search

        dataset = NasDataset.objects.filter(code="mnist").first()
        self.assertIsNotNone(dataset, "缺少 mnist 数据集记录, 请先 migrate")

        task = SimpleNamespace(dataset=dataset)
        params = {
            "warmup_epochs": 1,
            "population_size": 2,
            "num_cycles": 2,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 2,
            "valid_max_batches": 1,
            "device": "cpu",
            "seed": 42,
        }

        class _Callbacks:
            def __init__(self):
                self.epochs = []

            def is_cancelled(self):
                return False

            def on_epoch(self, epoch, metrics):
                self.epochs.append((epoch, metrics))

            def on_epoch_start(self, epoch):
                pass

            def heartbeat(self, msg=None):
                pass

            def log(self, *args):
                pass

        callbacks = _Callbacks()
        result = run_search(task, params, callbacks)

        self.assertIn("genotype", result)
        self.assertIsNotNone(result["best_acc"])
        self.assertEqual(result["population_size"], 2)
        self.assertEqual(result["num_cycles"], 2)
        self.assertEqual(len(callbacks.epochs), 5)
        cycle_epochs = [m for _, m in callbacks.epochs if (m.get("extra") or {}).get("phase") == "cycle"]
        init_epochs = [m for _, m in callbacks.epochs if (m.get("extra") or {}).get("phase") == "init"]
        self.assertEqual(len(cycle_epochs), 2)
        self.assertEqual(len(init_epochs), 2)


class SnasSearchIntegrationTest(TestCase):
    """真实 PyTorch 训练: SNAS run_search CPU 最小配置(MNIST, max_batches=1)"""

    def test_run_search_cpu_minimal(self):
        try:
            import torch
        except ImportError:
            self.skipTest("torch 未安装")

        from nas.models import NasDataset
        from nas.algorithms.snas.search import run_search

        dataset = NasDataset.objects.filter(code="mnist").first()
        self.assertIsNotNone(dataset, "缺少 mnist 数据集记录, 请先 migrate")

        task = SimpleNamespace(dataset=dataset)
        params = {
            "epochs": 2,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 2,
            "arch_learning_rate": 0.0003,
            "temperature": 1.0,
            "device": "cpu",
            "seed": 42,
        }

        class _Callbacks:
            def __init__(self):
                self.epochs = []

            def is_cancelled(self):
                return False

            def on_epoch(self, epoch, metrics):
                self.epochs.append((epoch, metrics))

            def on_epoch_start(self, epoch):
                pass

            def heartbeat(self, msg=None):
                pass

            def log(self, *args):
                pass

        callbacks = _Callbacks()
        result = run_search(task, params, callbacks)

        self.assertIn("genotype", result)
        self.assertIsNotNone(result["best_acc"])
        self.assertEqual(len(callbacks.epochs), 2)
        for _, metrics in callbacks.epochs:
            extra = metrics.get("extra") or {}
            self.assertIn("temperature", extra)
            self.assertIn("alphas", extra)
            alphas = extra["alphas"]
            self.assertIn("normal", alphas)
            self.assertIn("genotype", alphas)


class DartsExportTest(TestCase):
    """DARTS 导出含 genotype / metrics_search / reproduce.sh"""

    def test_export_includes_core_files(self):
        import io
        import zipfile

        from django.core.management import call_command

        from nas.export import build_task_export_zip
        from nas.models import NasTask

        call_command("nas_seed_demo", "--only", "darts", "--force")
        task = NasTask.objects.select_related("algorithm", "dataset").filter(task_name__contains="DARTS").first()
        self.assertIsNotNone(task)

        data, name = build_task_export_zip(task)
        self.assertIsNotNone(data)
        self.assertTrue(name.endswith(".zip"))

        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            self.assertTrue(any(n.endswith("genotype.json") for n in names))
            self.assertTrue(any(n.endswith("metrics_search.csv") for n in names))
            self.assertTrue(any(n.endswith("reproduce.sh") for n in names))
            self.assertTrue(any(n.endswith("summary.json") for n in names))


class ReExportTest(TestCase):
    """RE 导出含 genotype / metrics_search / reproduce.sh"""

    def test_export_includes_core_files(self):
        import io
        import zipfile

        from django.core.management import call_command

        from nas.export import build_task_export_zip
        from nas.models import NasTask

        call_command("nas_seed_demo", "--only", "re", "--force")
        task = NasTask.objects.select_related("algorithm", "dataset").filter(
            task_name="【演示】RE · MNIST 快速搜索",
        ).first()
        self.assertIsNotNone(task)

        data, name = build_task_export_zip(task)
        self.assertIsNotNone(data)
        self.assertTrue(name.endswith(".zip"))

        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            self.assertTrue(any(n.endswith("genotype.json") for n in names))
            self.assertTrue(any(n.endswith("metrics_search.csv") for n in names))
            self.assertTrue(any(n.endswith("reproduce.sh") for n in names))


class SnasExportTest(TestCase):
    """SNAS 导出含 genotype / metrics_search / reproduce.sh"""

    def test_export_includes_core_files(self):
        import io
        import zipfile

        from django.core.management import call_command

        from nas.export import build_task_export_zip
        from nas.models import NasTask

        call_command("nas_seed_demo", "--only", "snas", "--force")
        task = NasTask.objects.select_related("algorithm", "dataset").filter(task_name__contains="SNAS").first()
        self.assertIsNotNone(task)

        data, name = build_task_export_zip(task)
        self.assertIsNotNone(data)
        self.assertTrue(name.endswith(".zip"))

        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            self.assertTrue(any(n.endswith("genotype.json") for n in names))
            self.assertTrue(any(n.endswith("metrics_search.csv") for n in names))
            self.assertTrue(any(n.endswith("reproduce.sh") for n in names))
            self.assertTrue(any(n.endswith("summary.json") for n in names))


class RspsSearchIntegrationTest(TestCase):
    """真实 PyTorch 训练: run_search CPU 最小配置(MNIST, max_batches=1)"""

    def test_run_search_cpu_minimal(self):
        try:
            import torch
        except ImportError:
            self.skipTest("torch 未安装")

        from nas.models import NasDataset
        from nas.algorithms.rsps.search import run_search

        dataset = NasDataset.objects.filter(code="mnist").first()
        self.assertIsNotNone(dataset, "缺少 mnist 数据集记录, 请先 migrate")

        task = SimpleNamespace(dataset=dataset)
        params = {
            "warmup_epochs": 1,
            "num_samples": 2,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 2,
            "valid_max_batches": 1,
            "device": "cpu",
            "seed": 42,
        }

        class _Callbacks:
            def __init__(self):
                self.epochs = []

            def is_cancelled(self):
                return False

            def on_epoch(self, epoch, metrics):
                self.epochs.append((epoch, metrics))

            def on_epoch_start(self, epoch):
                pass

            def heartbeat(self, msg=None):
                pass

            def log(self, *args):
                pass

        callbacks = _Callbacks()
        result = run_search(task, params, callbacks)

        self.assertIn("genotype", result)
        self.assertEqual(result["samples_evaluated"], 2)
        self.assertIsNotNone(result["best_acc"])
        self.assertEqual(len(result["sample_history"]), 2)
        for item in result["sample_history"]:
            self.assertIn("step", item)
            self.assertIn("is_best", item)
        self.assertEqual(len(callbacks.epochs), 3)
        sample_epochs = [m for _, m in callbacks.epochs if (m.get("extra") or {}).get("phase") == "sample"]
        self.assertEqual(len(sample_epochs), 2)
        for metrics in sample_epochs:
            self.assertIn("genotype", metrics.get("extra") or {})
        warmup_epochs = [m for _, m in callbacks.epochs if (m.get("extra") or {}).get("phase") == "warmup"]
        self.assertEqual(len(warmup_epochs), 1)
        self.assertTrue(warmup_epochs[0].get("extra", {}).get("val_probe"))

    def test_warmup_best_keeps_probe_genotype(self):
        from unittest.mock import patch

        from nas.models import NasDataset
        from nas.algorithms.darts.genotypes import genotype_to_dict
        from nas.algorithms.rsps import search as rsps_search
        from nas.algorithms.rsps.search import run_search

        dataset = NasDataset.objects.filter(code="mnist").first()
        self.assertIsNotNone(dataset, "缺少 mnist 数据集记录, 请先 migrate")

        task = SimpleNamespace(dataset=dataset, algorithm=None)
        params = {
            "warmup_epochs": 1,
            "num_samples": 2,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 1,
            "valid_max_batches": 1,
            "device": "cpu",
            "seed": 42,
        }

        captured_probe = {}

        class _Callbacks:
            def is_cancelled(self):
                return False

            def on_epoch(self, epoch, metrics):
                pass

            def on_epoch_start(self, epoch):
                pass

            def heartbeat(self, msg=None):
                pass

            def log(self, *args):
                pass

        call_idx = {"n": 0}

        def _infer_side_effect(valid_queue, model, genotype, criterion, device, max_batches=None):
            call_idx["n"] += 1
            if call_idx["n"] == 1:
                captured_probe["genotype"] = genotype
                return 0.1, 99.0
            return 0.5, 10.0

        with patch.object(rsps_search, "_infer_genotype", side_effect=_infer_side_effect):
            result = run_search(task, params, _Callbacks())

        self.assertEqual(result["best_acc"], 99.0)
        self.assertIsNotNone(captured_probe.get("genotype"))
        self.assertEqual(
            genotype_to_dict(result["genotype"]),
            genotype_to_dict(captured_probe["genotype"]),
        )


class RspsExportTest(TestCase):
    """RSPS 导出含 sample_history / sample_genotypes"""

    def test_export_includes_sample_files(self):
        import io
        import zipfile

        from django.core.management import call_command

        from nas.export import build_task_export_zip
        from nas.models import NasTask

        call_command("nas_seed_demo", "--only", "rsps", "--force")
        task = NasTask.objects.select_related("algorithm", "dataset").filter(task_name__contains="RSPS").first()
        self.assertIsNotNone(task)

        data, name = build_task_export_zip(task)
        self.assertIsNotNone(data)
        self.assertTrue(name.endswith(".zip"))

        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            self.assertTrue(any(n.endswith("sample_history.json") for n in names))
            self.assertTrue(any(n.endswith("sample_genotypes.json") for n in names))
            self.assertTrue(any(n.endswith("sample_history.csv") for n in names))
            search_csv = next(n for n in names if n.endswith("metrics_search.csv"))
            csv_body = zf.read(search_csv).decode("utf-8")
            self.assertIn("extra_phase", csv_body)


class RetrainAlignmentTest(SimpleTestCase):
    def test_validate_retrain_alignment_rejects_downscale(self):
        from nas.validation import validate_retrain_alignment

        errors = validate_retrain_alignment(
            {"init_channels": 16, "layers": 8},
            {"init_channels": 8, "layers": 4},
        )
        self.assertEqual(len(errors), 2)
        self.assertIn("初始通道数", errors[0])
        self.assertIn("网络层数", errors[1])

    def test_validate_retrain_alignment_allows_paper_upscale(self):
        from nas.validation import validate_retrain_alignment

        errors = validate_retrain_alignment(
            {"init_channels": 16, "layers": 8},
            {"init_channels": 36, "layers": 20},
        )
        self.assertEqual(errors, [])

    def test_validate_retrain_alignment_allows_equal_scale(self):
        from nas.validation import validate_retrain_alignment

        errors = validate_retrain_alignment(
            {"init_channels": 8, "layers": 4},
            {"init_channels": 8, "layers": 4},
        )
        self.assertEqual(errors, [])

    def test_inherit_retrain_from_search(self):
        from nas.validation import inherit_retrain_from_search

        merged = inherit_retrain_from_search(
            {"init_channels": 8, "layers": 4, "device": "cpu"},
            {"epochs": 20},
        )
        self.assertEqual(merged["init_channels"], 8)
        self.assertEqual(merged["layers"], 4)


class PresetInferTest(TestCase):
    def test_infer_search_preset_darts_quick(self):
        from nas.algorithms.presets import infer_search_preset
        from nas.models import NasAlgorithm

        algo = NasAlgorithm.objects.filter(code="darts").first()
        if not algo:
            self.skipTest("缺少 darts 算法记录")
        preset = infer_search_preset(algo, {"epochs": 3, "init_channels": 8, "layers": 4, "max_batches": 8})
        self.assertEqual(preset, "quick")

    def test_infer_search_preset_re_quick(self):
        from nas.algorithms.presets import infer_search_preset
        from nas.models import NasAlgorithm

        algo = NasAlgorithm.objects.filter(code="re").first()
        self.assertIsNotNone(algo)
        preset = infer_search_preset(
            algo,
            {
                "warmup_epochs": 1,
                "population_size": 4,
                "num_cycles": 4,
                "init_channels": 8,
                "layers": 4,
                "batch_size": 32,
                "max_batches": 4,
                "valid_max_batches": 2,
                "device": "cpu",
            },
        )
        self.assertEqual(preset, "quick")

    def test_infer_search_preset_snas_quick(self):
        from nas.algorithms.presets import infer_search_preset
        from nas.models import NasAlgorithm

        algo = NasAlgorithm.objects.filter(code="snas").first()
        self.assertIsNotNone(algo)
        preset = infer_search_preset(
            algo,
            {
                "epochs": 3,
                "init_channels": 8,
                "layers": 4,
                "batch_size": 32,
                "arch_learning_rate": 0.0003,
                "temperature": 1.0,
                "max_batches": 8,
                "device": "cpu",
            },
        )
        self.assertEqual(preset, "quick")

    def test_infer_search_preset_rsps_demo(self):
        from nas.algorithms.presets import infer_search_preset
        from nas.models import NasAlgorithm

        algo = NasAlgorithm.objects.filter(code="rsps").first()
        if not algo:
            self.skipTest("缺少 rsps 算法记录")
        preset = infer_search_preset(
            algo,
            {"warmup_epochs": 2, "num_samples": 8, "init_channels": 8, "layers": 4, "valid_max_batches": 4},
        )
        self.assertEqual(preset, "demo")


class CompareBaselineTest(TestCase):
    def test_baseline_row_rsps_only(self):
        from django.core.management import call_command

        from nas.models import NasTask
        from nas.views import _task_baseline_row, build_baseline_compare_data

        call_command("nas_seed_demo", "--only", "rsps", "--force")
        task = NasTask.objects.select_related("algorithm", "dataset").filter(task_name__contains="RSPS").first()
        self.assertIsNotNone(task)

        row = _task_baseline_row(task)
        self.assertEqual(row["algorithm_code"], "rsps")
        self.assertIsNotNone(row["search_best_acc"])

        data = build_baseline_compare_data(task)
        self.assertTrue(data["supported"])
        self.assertEqual(data["peer_algorithm_code"], "darts")
        self.assertIsNone(data["peer"])

    def test_baseline_compare_both_demos(self):
        from django.core.management import call_command

        from nas.models import NasTask
        from nas.views import build_baseline_compare_data

        call_command("nas_seed_demo", "--force")
        rsps_task = NasTask.objects.select_related("algorithm", "dataset").filter(task_name__contains="RSPS").first()
        darts_task = NasTask.objects.select_related("algorithm", "dataset").filter(task_name__contains="DARTS").first()
        self.assertIsNotNone(rsps_task)
        self.assertIsNotNone(darts_task)

        rsps_data = build_baseline_compare_data(rsps_task)
        self.assertTrue(rsps_data["supported"])
        self.assertEqual(rsps_data["peer_algorithm_code"], "darts")
        self.assertIsNotNone(rsps_data["peer"])
        self.assertEqual(rsps_data["peer"]["algorithm_code"], "darts")

        darts_data = build_baseline_compare_data(darts_task)
        self.assertTrue(darts_data["supported"])
        self.assertEqual(darts_data["peer_algorithm_code"], "rsps")
        self.assertIsNotNone(darts_data["peer"])
        self.assertEqual(darts_data["peer"]["algorithm_code"], "rsps")
        self.assertIn("fairness_note", darts_data)
        self.assertIn("preset_matched", darts_data)
        self.assertIn("search_preset", darts_data["current"])


class NasSeedDemoTest(TestCase):
    """nas_seed_demo: RSPS/SNAS 演示任务含扩展指标"""

    def test_seed_re_demo_creates_cycle_metrics(self):
        from django.core.management import call_command

        from nas.models import NasMetric, NasTask

        call_command("nas_seed_demo", "--only", "re", "--force")
        task = NasTask.objects.filter(task_name="【演示】RE · MNIST 快速搜索").first()
        self.assertIsNotNone(task)
        cycles = NasMetric.objects.filter(task=task, extra__phase="cycle")
        inits = NasMetric.objects.filter(task=task, extra__phase="init")
        self.assertEqual(cycles.count(), 4)
        self.assertEqual(inits.count(), 4)
        self.assertIsNotNone(task.result)
        self.assertIn("cycle_history", task.result.result_payload or {})

    def test_seed_snas_demo_creates_alpha_metrics(self):
        from django.core.management import call_command

        from nas.models import NasMetric, NasTask

        call_command("nas_seed_demo", "--only", "snas", "--force")
        task = NasTask.objects.filter(task_name__contains="SNAS").first()
        self.assertIsNotNone(task)
        metrics = NasMetric.objects.filter(task=task, phase="search").order_by("epoch")
        self.assertEqual(metrics.count(), 5)
        for metric in metrics:
            extra = metric.extra or {}
            self.assertIn("alphas", extra)
            self.assertIn("temperature", extra)
        self.assertIsNotNone(task.result)
        self.assertIsNotNone(task.result.genotype)

    def test_seed_rsps_demo_creates_sample_metrics(self):
        from django.core.management import call_command

        from nas.models import NasMetric, NasTask

        call_command("nas_seed_demo", "--only", "rsps", "--force")
        task = NasTask.objects.filter(task_name__contains="RSPS").first()
        self.assertIsNotNone(task)
        samples = NasMetric.objects.filter(task=task, extra__phase="sample")
        self.assertEqual(samples.count(), 4)
        self.assertIsNotNone(task.result)
        self.assertIn("sample_history", task.result.result_payload or {})


class DatasetMetaTest(SimpleTestCase):
    def test_resolve_data_source_type(self):
        from nas.datasets.meta import (
            DATA_SOURCE_AUTO,
            DATA_SOURCE_MANUAL_DOWNLOAD,
            DATA_SOURCE_MANUAL_PATH,
            resolve_data_source_type,
        )

        self.assertEqual(resolve_data_source_type("cifar10"), DATA_SOURCE_AUTO)
        self.assertEqual(resolve_data_source_type("food101"), DATA_SOURCE_AUTO)
        self.assertEqual(resolve_data_source_type("imagenet1k"), DATA_SOURCE_MANUAL_PATH)
        self.assertEqual(resolve_data_source_type("imagenet10"), DATA_SOURCE_MANUAL_PATH)
        self.assertEqual(resolve_data_source_type("imagefolder"), DATA_SOURCE_MANUAL_PATH)
        self.assertEqual(resolve_data_source_type("imagefolder_custom"), DATA_SOURCE_MANUAL_PATH)
        self.assertEqual(resolve_data_source_type("imagenet16_120"), DATA_SOURCE_MANUAL_DOWNLOAD)
        self.assertEqual(resolve_data_source_type("stanford_cars"), DATA_SOURCE_MANUAL_DOWNLOAD)


class DatasetsRegistryTest(SimpleTestCase):
    def test_builtin_datasets_registered(self):
        from nas.datasets import list_supported_datasets

        codes = list_supported_datasets()
        for code in (
            "cifar10", "cifar100", "mnist",
            "svhn", "fashion_mnist", "tiny_imagenet",
            "stl10", "imagenet16_120",
            "imagenet1k", "imagenet100", "imagenet10",
            "food101", "oxford_pets", "dtd",
            "stanford_cars", "fgvc_aircraft", "places365",
            "emnist", "kmnist",
        ):
            self.assertIn(code, codes)


class PresetCatalogTest(TestCase):
    def test_get_preset_catalog_darts_and_rsps(self):
        from nas.algorithms.presets import get_preset_catalog
        from nas.models import NasAlgorithm

        darts = NasAlgorithm.objects.filter(code="darts").first()
        rsps = NasAlgorithm.objects.filter(code="rsps").first()
        self.assertIsNotNone(darts)
        self.assertIsNotNone(rsps)

        darts_catalog = get_preset_catalog(darts)
        rsps_catalog = get_preset_catalog(rsps)
        self.assertIn("search", darts_catalog)
        self.assertIn("retrain_hints", rsps_catalog)
        self.assertIn("paper", darts_catalog["search_hints"])
        self.assertIn("retrain_scale", darts_catalog["notes"])

    def test_algorithm_serializer_includes_preset_catalog(self):
        from nas.models import NasAlgorithm
        from nas.serializers import NasAlgorithmSerializer

        algo = NasAlgorithm.objects.filter(code="darts").first()
        self.assertIsNotNone(algo)
        data = NasAlgorithmSerializer(algo).data
        self.assertIn("preset_catalog", data)
        self.assertIn("search", data["preset_catalog"])

    def test_get_preset_catalog_re(self):
        from nas.algorithms.presets import get_preset_catalog
        from nas.models import NasAlgorithm

        algo = NasAlgorithm.objects.filter(code="re").first()
        self.assertIsNotNone(algo)
        catalog = get_preset_catalog(algo)
        self.assertIn("search", catalog)
        self.assertIn("population_size", catalog["search"]["quick"])
        self.assertIn("retrain", catalog)

    def test_re_params_schema_has_export_onnx(self):
        from nas.models import NasAlgorithm

        algo = NasAlgorithm.objects.filter(code="re").first()
        self.assertIsNotNone(algo)
        self.assertIn("population_size", algo.params_schema)
        self.assertIn("num_cycles", algo.params_schema)
        self.assertIn("export_onnx", algo.retrain_params_schema)

    def test_builtin_algorithm_descriptions(self):
        from nas.algorithms.descriptions import ALGORITHM_DESCRIPTIONS
        from nas.models import NasAlgorithm

        for code in ("darts", "snas", "rsps", "re"):
            algo = NasAlgorithm.objects.filter(code=code).first()
            self.assertIsNotNone(algo, code)
            self.assertTrue((algo.description or "").strip(), code)
            self.assertIn(code, ALGORITHM_DESCRIPTIONS)
            self.assertEqual(algo.description, ALGORITHM_DESCRIPTIONS[code])

    def test_get_preset_catalog_snas(self):
        from nas.algorithms.presets import get_preset_catalog
        from nas.models import NasAlgorithm

        algo = NasAlgorithm.objects.filter(code="snas").first()
        self.assertIsNotNone(algo)
        catalog = get_preset_catalog(algo)
        self.assertIn("search", catalog)
        self.assertIn("arch_learning_rate", catalog["search"]["quick"])
        self.assertIn("retrain", catalog)

    def test_snas_params_schema_has_arch_learning_rate(self):
        from nas.models import NasAlgorithm

        algo = NasAlgorithm.objects.filter(code="snas").first()
        self.assertIsNotNone(algo)
        self.assertIn("arch_learning_rate", algo.params_schema)
        self.assertIn("temperature", algo.params_schema)
        self.assertIn("epochs", algo.retrain_params_schema)
        self.assertIn("export_onnx", algo.retrain_params_schema)


class AlgorithmScaffoldTest(TestCase):
    """算法脚手架: 文件生成 + 创建 API 自动 scaffold"""

    CODE = "_test_ui_scaffold_algo"

    def _cleanup_artifacts(self):
        from django.conf import settings

        from nas.models import NasAlgorithm

        algo_dir = os.path.join(settings.BASE_DIR, "plugins", "nas", "algorithms", self.CODE)
        test_file = os.path.join(settings.BASE_DIR, "plugins", "nas", f"tests_scaffold_{self.CODE}.py")
        if os.path.isdir(algo_dir):
            import shutil

            shutil.rmtree(algo_dir)
        if os.path.isfile(test_file):
            os.remove(test_file)
        NasAlgorithm.objects.filter(code=self.CODE).delete()

    def setUp(self):
        self._cleanup_artifacts()

    def tearDown(self):
        self._cleanup_artifacts()

    def test_scaffold_algorithm_creates_runner(self):
        from nas.scaffold import default_entry, normalize_algorithm_code, scaffold_algorithm

        self.assertEqual(normalize_algorithm_code("My-Algo"), "my_algo")
        result = scaffold_algorithm(self.CODE, "Test Algo")
        self.assertTrue(result["created_runner"])
        self.assertTrue(os.path.isfile(result["runner_path"]))
        self.assertEqual(result["entry"], default_entry(self.CODE))

    def test_scaffold_skips_existing_without_force(self):
        from nas.scaffold import scaffold_algorithm

        first = scaffold_algorithm(self.CODE, "Test Algo")
        second = scaffold_algorithm(self.CODE, "Test Algo", force=False)
        self.assertTrue(first["created_runner"])
        self.assertFalse(second["created_runner"])
        self.assertTrue(second["skipped_runner"])

    def test_algorithm_create_via_serializer(self):
        from nas.models import NasAlgorithm
        from nas.serializers import NasAlgorithmSerializer

        ser = NasAlgorithmSerializer(
            data={
                "name": "UI Test",
                "code": self.CODE,
                "status": True,
            }
        )
        self.assertTrue(ser.is_valid(), ser.errors)
        instance = ser.save()
        self.assertTrue(NasAlgorithm.objects.filter(id=instance.id).exists())
        self.assertEqual(instance.entry, f"nas.algorithms.{self.CODE}.runner")
        self.assertEqual(instance.default_params.get("epochs"), 10)
        meta = getattr(ser, "_scaffold_meta", {})
        self.assertTrue(meta.get("runner_loaded"))
        self.assertTrue(meta.get("next_steps"))

    def test_algorithm_viewset_create_includes_scaffold_meta(self):
        from rest_framework.request import Request
        from rest_framework.test import APIRequestFactory

        from nas.views import NasAlgorithmViewSet

        payload = {"name": "ViewSet Test", "code": self.CODE, "status": True}
        django_request = APIRequestFactory().post("/api/nas/algorithm/", payload, format="json")
        request = Request(django_request)
        request._full_data = payload
        viewset = NasAlgorithmViewSet()
        viewset.action = "create"
        viewset.request = request
        viewset.format_kwarg = None
        response = viewset.create(request)
        self.assertEqual(response.status_code, 200)
        self.assertIn("scaffold_meta", response.data["data"])
        self.assertTrue(response.data["data"]["scaffold_meta"].get("runner_loaded"))


class NasApiActionTest(TestCase):
    """ViewSet action 直连测试(绕过 HTTP 鉴权层)"""

    def _request(self, method="get", path="/"):
        from rest_framework.request import Request
        from rest_framework.test import APIRequestFactory

        factory = APIRequestFactory()
        django_request = getattr(factory, method)(path, HTTP_USER_AGENT="nas-test")
        return Request(django_request)

    def test_health_action(self):
        from nas.views import NasTaskViewSet

        viewset = NasTaskViewSet()
        response = viewset.health(self._request())
        self.assertEqual(response.status_code, 200)
        self.assertIn("data", response.data)

    def test_active_action(self):
        from nas.views import NasTaskViewSet

        viewset = NasTaskViewSet()
        response = viewset.active(self._request())
        self.assertEqual(response.status_code, 200)
        data = response.data["data"]
        self.assertIn("count", data)
        self.assertIn("ids", data)
        self.assertIsInstance(data["ids"], list)
        self.assertEqual(data["count"], len(data["ids"]))

    def test_dashboard_action(self):
        from nas.views import NasTaskViewSet

        viewset = NasTaskViewSet()
        response = viewset.dashboard(self._request())
        self.assertEqual(response.status_code, 200)
        data = response.data["data"]
        self.assertIn("stats", data)
        self.assertIn("recent_tasks", data)
        stats = data["stats"]
        for key in ("total", "running", "pending", "today_completed", "today_failed", "success_rate"):
            self.assertIn(key, stats)
        self.assertIsInstance(data["recent_tasks"], list)
        self.assertIn("active_tasks", data)
        self.assertIn("best_task", data)
        self.assertIsInstance(data["active_tasks"], list)

    def test_worker_status_action(self):
        from nas.views import NasTaskViewSet

        viewset = NasTaskViewSet()
        response = viewset.worker_status(self._request())
        self.assertEqual(response.status_code, 200)
        self.assertIn("redis", response.data["data"])

    def test_export_action_returns_zip(self):
        from django.core.management import call_command

        from nas.models import NasTask
        from nas.views import NasTaskViewSet

        call_command("nas_seed_demo", "--only", "darts", "--force")
        task = NasTask.objects.filter(task_name__contains="DARTS").first()
        self.assertIsNotNone(task)

        viewset = NasTaskViewSet()
        response = viewset.export(self._request(), pk=task.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/zip")
        self.assertTrue(len(response.content) > 100)

    def test_submit_action_resets_task(self):
        from unittest.mock import patch

        from django.core.management import call_command

        from nas.models import NasMetric, NasResult, NasTask
        from nas.views import NasTaskViewSet

        call_command("nas_seed_demo", "--only", "darts", "--force")
        task = NasTask.objects.filter(task_name__contains="DARTS").first()
        self.assertIsNotNone(task)
        NasTask.objects.filter(id=task.id).update(status="success", current_phase="search")

        viewset = NasTaskViewSet()
        with patch("nas.cli_actions.dispatch_task", return_value="thread"):
            response = viewset.submit(self._request(method="post"), pk=task.id)

        self.assertEqual(response.status_code, 200)
        task.refresh_from_db()
        self.assertEqual(task.status, "pending")
        self.assertEqual(task.current_phase, "search")
        self.assertFalse(NasMetric.objects.filter(task_id=task.id).exists())
        self.assertFalse(NasResult.objects.filter(task_id=task.id).exists())

    def test_metrics_queryset_for_task(self):
        from django.core.management import call_command

        from nas.models import NasMetric, NasTask

        call_command("nas_seed_demo", "--only", "rsps", "--force")
        task = NasTask.objects.filter(task_name__contains="RSPS").first()
        self.assertIsNotNone(task)
        metrics = NasMetric.objects.filter(task_id=task.id).order_by("epoch")
        self.assertGreater(metrics.count(), 0)
        self.assertEqual(metrics.first().phase, "search")


class ImageFolderDatasetTest(TestCase):
    """ImageFolder 自定义数据集校验与注册"""

    def test_validate_dataset_ready_requires_path(self):
        from nas.models import NasDataset
        from nas.validation import validate_dataset_ready

        ds = NasDataset(code="imagefolder", name="test", path="", task_type="classification")
        err = validate_dataset_ready(ds)
        self.assertIn("必须配置数据路径", err)

    def test_imagefolder_registered(self):
        from nas.datasets.registry import SEARCH_BUILDERS

        self.assertIn("imagefolder", SEARCH_BUILDERS)

    def test_resolve_imagefolder_alias_code(self):
        from nas.datasets.imagefolder import resolve_imagefolder_builder
        from nas.datasets.registry import SEARCH_BUILDERS

        builder = resolve_imagefolder_builder("imagefolder_mydata", SEARCH_BUILDERS)
        self.assertIsNotNone(builder)


class ImageNetLocalTest(SimpleTestCase):
    """ImageNet-1k/100 路径校验与类别过滤(不依赖真实数据)"""

    def test_validate_imagenet_requires_path_and_val(self):
        from nas.models import NasDataset
        from nas.validation import validate_dataset_ready

        ds = NasDataset(code="imagenet1k", name="test", path="", task_type="classification")
        err = validate_dataset_ready(ds)
        self.assertIn("必须配置数据路径", err)

    def test_filtered_imagefolder_limits_classes(self):
        import tempfile
        from pathlib import Path

        from nas.datasets.imagenet import _FilteredImageFolder

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for cls in ("cls_a", "cls_b", "cls_c"):
                class_dir = root / cls
                class_dir.mkdir()
                (class_dir / "img.jpg").write_bytes(b"\xff\xd8\xff")

            dataset = _FilteredImageFolder(str(root), transform=None, num_classes=2)
            self.assertEqual(dataset.classes, ["cls_a", "cls_b"])
            self.assertEqual(len(dataset), 2)


class ImageNet16LocalTest(SimpleTestCase):
    """ImageNet16-120 路径解析与 Dataset 读取(不触发真实下载)"""

    def test_resolve_imagenet16_root(self):
        import tempfile
        from pathlib import Path

        from nas.datasets.imagenet16_120 import (
            IMAGENET16_DIRNAME,
            ImageNet16Dataset,
            _has_imagenet16_files,
            _resolve_imagenet16_root,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_root = root / IMAGENET16_DIRNAME
            data_root.mkdir()
            for name, _ in (
                ("train_data_batch_1", None),
                ("train_data_batch_2", None),
                ("train_data_batch_3", None),
                ("train_data_batch_4", None),
                ("train_data_batch_5", None),
                ("train_data_batch_6", None),
                ("train_data_batch_7", None),
                ("train_data_batch_8", None),
                ("train_data_batch_9", None),
                ("train_data_batch_10", None),
                ("val_data", None),
            ):
                (data_root / name).write_bytes(b"stub")

            self.assertTrue(_has_imagenet16_files(str(data_root)))
            self.assertEqual(_resolve_imagenet16_root(str(root)), str(data_root))
            self.assertEqual(_resolve_imagenet16_root(str(data_root)), str(data_root))

    def test_imagenet16_dataset_filters_classes(self):
        import pickle
        import tempfile
        from pathlib import Path

        import numpy as np

        from nas.datasets.imagenet16_120 import TRAIN_FILES, VAL_FILE, ImageNet16Dataset

        payload = {
            "data": np.zeros((4, 768), dtype=np.uint8),
            "labels": [1, 2, 121, 3],
        }
        empty_payload = {
            "data": np.zeros((0, 768), dtype=np.uint8),
            "labels": [],
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for idx, (name, _checksum) in enumerate(TRAIN_FILES):
                content = payload if idx == 0 else empty_payload
                with open(root / name, "wb") as fh:
                    pickle.dump(content, fh)
            with open(root / VAL_FILE[0], "wb") as fh:
                pickle.dump(empty_payload, fh)

            dataset = ImageNet16Dataset(str(root), True, transform=None, num_classes=120)
            self.assertEqual(len(dataset), 3)
            self.assertEqual(dataset[0][1], 0)
            self.assertEqual(dataset[2][1], 2)


class TinyImageNetLocalTest(SimpleTestCase):
    """Tiny ImageNet 本地目录整理(不触发网络下载)"""

    def test_val_sorted_and_flat_train_layout(self):
        import tempfile
        from pathlib import Path

        from nas.datasets.tiny_imagenet import (
            TINY_IMAGENET_DIRNAME,
            VAL_SORTED_DIRNAME,
            _class_imagefolder,
            _ensure_tiny_imagenet_ready,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_root = root / TINY_IMAGENET_DIRNAME
            train_dir = data_root / "train" / "n00000001" / "images"
            val_images = data_root / "val" / "images"
            train_dir.mkdir(parents=True)
            val_images.mkdir(parents=True)
            (train_dir / "a.jpeg").write_bytes(b"\xff\xd8\xff")
            (val_images / "b.jpeg").write_bytes(b"\xff\xd8\xff")
            (data_root / "val" / "val_annotations.txt").write_text(
                "b.jpeg\tn00000001\n", encoding="utf-8",
            )

            _, resolved_train, val_sorted = _ensure_tiny_imagenet_ready(str(root))
            self.assertTrue(Path(resolved_train).is_dir())
            self.assertTrue((Path(val_sorted) / "n00000001" / "b.jpeg").exists())

            dataset = _class_imagefolder(resolved_train, transform=None)
            self.assertEqual(len(dataset), 1)
            self.assertEqual(dataset.classes, ["n00000001"])


class NasCliActionsTest(TestCase):
    """CLI 共用动作: 创建任务 / 提交搜索"""

    def test_create_task_from_config(self):
        from nas.cli_actions import create_task_from_config
        from nas.models import NasTask

        task = create_task_from_config({
            "algorithm": "darts",
            "dataset": "mnist",
            "search_params": {"epochs": 1, "device": "cpu"},
            "task_name": "CLI测试任务",
        })
        self.assertIsInstance(task, NasTask)
        self.assertEqual(task.task_name, "CLI测试任务")
        self.assertEqual(task.algorithm.code, "darts")

    def test_nas_submit_no_dispatch(self):
        from django.core.management import call_command

        from nas.cli_actions import create_task_from_config
        from nas.models import NasTask

        task = create_task_from_config({
            "algorithm": "darts",
            "dataset": "mnist",
            "search_params": {"epochs": 1, "device": "cpu"},
        })
        call_command("nas_submit", task_id=task.id, phase="search", no_dispatch=True)
        task.refresh_from_db()
        self.assertEqual(task.status, "pending")
        self.assertEqual(task.current_phase, "search")


class RegistryEntryPointTest(TestCase):
    """entry_points 插件算法解析"""

    def test_list_registered_algorithms(self):
        from nas.algorithms.registry import list_registered_algorithms

        codes = list_registered_algorithms()
        self.assertIn("darts", codes)
        self.assertIn("rsps", codes)


class ParetoAnalysisTest(TestCase):
    """Pareto 前沿计算"""

    def test_compute_pareto_frontier(self):
        from nas.analysis.pareto import compute_pareto_frontier

        points = [
            {"task_id": 1, "eval_best_acc": 90.0, "params_m": 1.0, "flops_m": 10.0},
            {"task_id": 2, "eval_best_acc": 88.0, "params_m": 0.5, "flops_m": 8.0},
            {"task_id": 3, "eval_best_acc": 85.0, "params_m": 2.0, "flops_m": 20.0},
        ]
        data = compute_pareto_frontier(points)
        self.assertIn(1, data["pareto_ids"])
        self.assertIn(2, data["pareto_ids"])
        self.assertNotIn(3, data["pareto_ids"])

    def test_pareto_min_cost_acc_not_raw_acc(self):
        """若误将准确率当最小化, 会选出低精度点; 100/acc 应保留高精度非支配解"""
        from nas.analysis.pareto import acc_min_cost, compute_pareto_frontier

        self.assertLess(acc_min_cost(99.0), acc_min_cost(22.0))
        points = [
            {"task_id": 1, "eval_best_acc": 22.0, "params_m": 0.04, "flops_m": 1.0},
            {"task_id": 2, "eval_best_acc": 99.0, "params_m": 0.19, "flops_m": 2.0},
            {"task_id": 3, "eval_best_acc": 62.0, "params_m": 0.38, "flops_m": 3.0},
            {"task_id": 4, "eval_best_acc": 78.0, "params_m": 0.42, "flops_m": 4.0},
        ]
        data = compute_pareto_frontier(points, objectives=("acc", "params"))
        self.assertEqual(set(data["pareto_ids"]), {1, 2, 3, 4})

    def test_pareto_2d_params_chart_objectives(self):
        from nas.analysis.pareto import compute_pareto_frontier

        points = [
            {"task_id": 1, "eval_best_acc": 90.0, "params_m": 1.0, "flops_m": 100.0},
            {"task_id": 2, "eval_best_acc": 88.0, "params_m": 0.5, "flops_m": 5.0},
            {"task_id": 3, "eval_best_acc": 85.0, "params_m": 2.0, "flops_m": 20.0},
        ]
        data = compute_pareto_frontier(points, objectives=("acc", "params"))
        self.assertIn(1, data["pareto_ids"])
        self.assertIn(2, data["pareto_ids"])
        self.assertNotIn(3, data["pareto_ids"])


class ExperimentGroupTest(TestCase):
    """实验组批量提交与汇总"""

    def test_batch_submit_experiment(self):
        from unittest.mock import patch

        from nas.experiment import batch_submit_experiment, summarize_experiment_group
        from nas.models import NasAlgorithm, NasDataset, NasExperimentGroup

        algo = NasAlgorithm.objects.get(code="darts")
        dataset = NasDataset.objects.get(code="mnist")
        group = NasExperimentGroup.objects.create(
            name="测试实验组",
            algorithm=algo,
            dataset=dataset,
            params={"epochs": 1, "device": "cpu", "max_batches": 1},
            seeds=[1, 2],
        )
        with patch("nas.experiment.submit_search") as mock_submit:
            mock_submit.side_effect = lambda task, dispatch=True: (task, "thread")
            tasks = batch_submit_experiment(group, dispatch=False)
        self.assertEqual(len(tasks), 2)
        summary = summarize_experiment_group(group)
        self.assertEqual(summary["task_count"], 2)
        self.assertEqual(summary["status"], "running")


class ErrorObservabilityTest(TestCase):
    """错误双语与日志尾部"""

    def test_humanize_error_en(self):
        from nas.errors import humanize_error_msg

        msg = humanize_error_msg("CUDA out of memory", lang="en")
        self.assertIn("GPU out of memory", msg)

    def test_read_task_log_tail(self):
        from nas.models import NasTask
        from nas.services import get_task_log_path, read_task_log_tail

        task = NasTask.objects.first()
        if not task:
            self.skipTest("无任务数据")
        path = get_task_log_path(task.id)
        with open(path, "w", encoding="utf-8") as fp:
            fp.write("\n".join(f"line{i}" for i in range(50)))
        task.log_path = path
        tail = read_task_log_tail(task, lines=5)
        self.assertIn("line49", tail)
        self.assertNotIn("line0", tail)


class NasMetricsApiTest(TestCase):
    """metrics 按 task 过滤(ORM + ViewSet 配置)"""

    def test_metrics_filter_by_task(self):
        from django.core.management import call_command

        from nas.models import NasMetric, NasTask
        from nas.views import NasMetricViewSet

        call_command("nas_seed_demo", "--only", "darts", "--force")
        task = NasTask.objects.filter(task_name__contains="DARTS").first()
        self.assertIsNotNone(task)
        metrics = NasMetric.objects.filter(task_id=task.id)
        self.assertGreater(metrics.count(), 0)
        self.assertIn("task", NasMetricViewSet.filterset_fields)


class ParetoApiTest(TestCase):
    """Pareto 对比 API"""

    def test_pareto_compare_action(self):
        from django.core.management import call_command

        from nas.models import NasTask
        from nas.views import NasTaskViewSet

        call_command("nas_seed_demo", "--only", "darts", "--force")
        call_command("nas_seed_demo", "--only", "rsps", "--force")
        ids = list(NasTask.objects.filter(status="success").values_list("id", flat=True)[:2])
        self.assertGreaterEqual(len(ids), 2)

        viewset = NasTaskViewSet()
        request = type("R", (), {"data": {"task_ids": ids}})()
        response = viewset.pareto_compare(request)
        self.assertEqual(response.status_code, 200)
        self.assertIn("frontier", response.data["data"])


class OperationLogLegacyTest(SimpleTestCase):
    """操作日志: 操作类型中文与摘要推断"""

    def test_task_update_label_and_summary(self):
        from dvadmin.system.operation_log_legacy import action_type_label, infer_summary

        self.assertEqual(action_type_label("task_update"), "更新任务")
        log = SimpleNamespace(
            summary="NAS任务 /api/nas/task/1/",
            action_type="task_update",
            request_path="/api/nas/task/1/",
            request_modular="NAS任务",
            request_body='{"task_name": "demo-run"}',
        )
        self.assertEqual(infer_summary(log), '更新任务「demo-run」')

    def test_task_update_with_task_object(self):
        from dvadmin.system.operation_log_legacy import infer_summary

        log = SimpleNamespace(
            summary=None,
            action_type="task_update",
            request_path="/api/nas/task/2/",
        )
        task = SimpleNamespace(id=2, task_name="rsps-quick")
        self.assertEqual(infer_summary(log, task=task), '更新任务「rsps-quick」')

    def test_infer_error_msg_from_python_dict_string(self):
        from dvadmin.system.operation_log_legacy import format_error_msg, infer_error_msg

        raw = "{'code': 400, 'msg': '无可用架构数据, 无法生成架构图'}"
        self.assertEqual(format_error_msg(raw), "无可用架构数据, 无法生成架构图")
        log = SimpleNamespace(status=False, error_msg=None, json_result=raw)
        self.assertEqual(infer_error_msg(log), "无可用架构数据, 无法生成架构图")

    def test_infer_error_msg_prefers_plain_text(self):
        from dvadmin.system.operation_log_legacy import infer_error_msg

        log = SimpleNamespace(status=False, error_msg="任务不存在", json_result="{'code': 400, 'msg': 'other'}")
        self.assertEqual(infer_error_msg(log), "任务不存在")


class RunnerBaseTest(TestCase):
    """runner_base: 重训前 genotype 校验"""

    def test_require_search_genotype_missing(self):
        from nas.algorithms.runner_base import require_search_genotype
        from nas.models import NasAlgorithm, NasDataset, NasTask

        algo = NasAlgorithm.objects.filter(code="darts").first()
        dataset = NasDataset.objects.filter(code="cifar10").first()
        self.assertIsNotNone(algo)
        self.assertIsNotNone(dataset)
        task = NasTask.objects.create(
            task_name="runner-base-test",
            algorithm=algo,
            dataset=dataset,
            params={"epochs": 1},
            status="pending",
            current_phase="retrain",
        )
        result = require_search_genotype(task.id, task, phase="retrain")
        self.assertIsNone(result)
        task.refresh_from_db()
        self.assertEqual(task.status, "failed")
        self.assertIn("genotype", task.error_msg or "")
