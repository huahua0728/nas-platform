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

from django.test import SimpleTestCase

from nas.validation import validate_params, validate_compatibility
from nas.algorithms.darts.genotypes import DARTS_V1, dict_to_genotype, genotype_to_dict
from nas.algorithms.darts.visualize import render_genotype_image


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
    """validate_compatibility: 算法 supported_task_types 与数据集 task_type 匹配"""

    def _algo(self, supported):
        return SimpleNamespace(name="DARTS", supported_task_types=supported)

    def _dataset(self, task_type):
        return SimpleNamespace(name="MNIST", task_type=task_type)

    def test_empty_supported_means_no_restriction(self):
        self.assertEqual(validate_compatibility(self._algo([]), self._dataset("detection")), "")

    def test_matching_task_type_passes(self):
        self.assertEqual(
            validate_compatibility(self._algo(["classification"]), self._dataset("classification")), ""
        )

    def test_mismatching_task_type_returns_error(self):
        err = validate_compatibility(self._algo(["classification"]), self._dataset("detection"))
        self.assertIn("仅支持任务类型", err)
        self.assertIn("classification", err)

    def test_none_supported_means_no_restriction(self):
        self.assertEqual(validate_compatibility(self._algo(None), self._dataset("segmentation")), "")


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
