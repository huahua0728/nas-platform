# -*- coding: utf-8 -*-
"""DARTS 派生网络 ONNX 导出(可选, 重训完成后)"""
import logging
import os

logger = logging.getLogger(__name__)


def export_darts_onnx(model, output_path, in_channels=3, image_size=32):
    """
    导出 eval 模式下的派生网络为 ONNX。
    返回 output_path 或 None(失败时)
    """
    try:
        import torch
    except ImportError:
        return None

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    model.eval()
    dummy = torch.randn(1, in_channels, image_size, image_size)
    device = next(model.parameters()).device
    dummy = dummy.to(device)
    try:
        torch.onnx.export(
            model,
            dummy,
            output_path,
            export_params=True,
            opset_version=11,
            do_constant_folding=True,
            input_names=["input"],
            output_names=["output"],
            dynamic_axes={"input": {0: "batch"}, "output": {0: "batch"}},
        )
        return output_path
    except Exception:
        logger.exception("ONNX 导出失败: %s", output_path)
        return None
