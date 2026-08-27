# -*- coding: utf-8 -*-
"""
DARTS架构可视化: 把genotype渲染为细胞结构图(PNG)
纯Pillow绘制, 不依赖graphviz系统组件, 开箱即用
每个细胞是一个DAG: 左侧2个细胞输入c(k-2)/c(k-1), 中间4个中间节点, 右侧concat输出节点
"""
import math
import os

from django.conf import settings
from PIL import Image, ImageDraw, ImageFont

CELL_W, CELL_H = 640, 480  # 单个细胞画布尺寸(逻辑像素)
MARGIN = 30                # 图像外边距
SS = 2                     # 超采样倍数: 先放大绘制再缩小, 让线条平滑

COLOR_BG = (255, 255, 255)
COLOR_BOX = (236, 239, 245)
COLOR_INPUT = (178, 216, 240)
COLOR_NODE = (198, 228, 198)
COLOR_CONCAT = (250, 214, 160)
COLOR_EDGE = (100, 100, 100)
COLOR_TEXT = (30, 30, 30)


def _font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # 低版本Pillow不支持size参数
        return ImageFont.load_default()


def _border_point(cx, cy, rx, ry, tx, ty):
    """椭圆中心朝(tx,ty)方向的射线与椭圆边界的交点, 用于让连线止于节点边缘"""
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    k = 1.0 / math.sqrt(dx * dx / (rx * rx) + dy * dy / (ry * ry))
    return cx + dx * k, cy + dy * k


def _cell_nodes(bx, by, s):
    """细胞内各节点: 2输入 / 4中间节点 / concat输出, 返回坐标-半径-标签-颜色"""
    nodes = {
        "in0": {"xy": (bx + 95 * s, by + CELL_H * 0.30 * s), "r": (58 * s, 28 * s), "label": "c(k-2)", "color": COLOR_INPUT},
        "in1": {"xy": (bx + 95 * s, by + CELL_H * 0.72 * s), "r": (58 * s, 28 * s), "label": "c(k-1)", "color": COLOR_INPUT},
        "concat": {"xy": (bx + (CELL_W - 95) * s, by + CELL_H * 0.51 * s), "r": (62 * s, 30 * s), "label": "concat", "color": COLOR_CONCAT},
    }
    for i in range(4):
        nodes[i] = {
            "xy": (bx + CELL_W * 0.52 * s, by + CELL_H * (0.20 + i * 0.20) * s),
            "r": (34 * s, 26 * s), "label": str(i), "color": COLOR_NODE,
        }
    return nodes


def _draw_cell(draw, bx, by, s, title, edges, concat, fonts):
    """绘制单个细胞: 外框 -> 连线与算子标签 -> 节点椭圆"""
    cw, ch = CELL_W * s, CELL_H * s
    draw.rounded_rectangle(
        [(bx, by), (bx + cw, by + ch)], radius=16 * s, fill=COLOR_BOX, outline=(180, 185, 195), width=2 * s
    )
    draw.text((bx + cw / 2, by + 26 * s), title, fill=COLOR_TEXT, font=fonts["title"], anchor="mm")

    nodes = _cell_nodes(bx, by, s)

    def node_key(src):
        # genotype中from的含义: 0/1=细胞输入, 2~5=中间节点0~3
        return "in0" if src == 0 else "in1" if src == 1 else src - 2

    # 统计同一对节点间的重复边数, 用于错开算子标签位置
    pair_count = {}
    edge_list = []
    for k, e in enumerate(edges):
        key = (node_key(e["from"]), k // 2)
        pair_count[key] = pair_count.get(key, 0) + 1
        edge_list.append((key[0], key[1], e.get("op", "")))
    for n in concat:  # 参与concat的中间节点连向输出节点
        edge_list.append((n - 2, "concat", ""))

    def edge_points(x1, y1, x2, y2, amp):
        """边的采样点: amp=0为直线, 否则向垂直方向鼓出成弧线"""
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1
        px, py = -dy / length, dx / length
        return [
            (x1 + dx * t + px * math.sin(math.pi * t) * amp, y1 + dy * t + py * math.sin(math.pi * t) * amp)
            for t in [i / 24 for i in range(25)]
        ]

    pair_seen = {}
    label_info = []
    for src_key, tgt_key, op in edge_list:
        sn, tn = nodes[src_key], nodes[tgt_key]
        sx, sy = sn["xy"]
        tx, ty = tn["xy"]
        x1, y1 = _border_point(sx, sy, *sn["r"], tx, ty)
        x2, y2 = _border_point(tx, ty, *tn["r"], sx, sy)
        # 跳过中间节点的长边向左鼓出成弧, 绕开被跳过的节点
        amp = -55 * s if isinstance(src_key, int) and isinstance(tgt_key, int) and tgt_key - src_key >= 2 else 0
        pts = edge_points(x1, y1, x2, y2, amp)
        draw.line(pts, fill=COLOR_EDGE, width=2 * s)
        (ax, ay), (bx2, by2) = pts[-2], pts[-1]
        ang = math.atan2(by2 - ay, bx2 - ax)
        draw.polygon(
            [
                (x2, y2),
                (x2 - 11 * s * math.cos(ang - 0.42), y2 - 11 * s * math.sin(ang - 0.42)),
                (x2 - 11 * s * math.cos(ang + 0.42), y2 - 11 * s * math.sin(ang + 0.42)),
            ],
            fill=COLOR_EDGE,
        )
        if not op:
            continue
        # 算子标签放在弧线顶点, 同一对节点的多条边沿垂直方向错开, 最后统一绘制避免被节点遮挡
        idx = pair_seen.get((src_key, tgt_key), 0)
        pair_seen[(src_key, tgt_key)] = idx + 1
        off = (idx - (pair_count[(src_key, tgt_key)] - 1) / 2) * 18 * s
        mx, my = pts[12]
        length = math.hypot(x2 - x1, y2 - y1) or 1
        px, py = -(y2 - y1) / length, (x2 - x1) / length
        label_info.append((mx + px * off, my + py * off, op))

    for n in nodes.values():
        x, y = n["xy"]
        rx, ry = n["r"]
        draw.ellipse([(x - rx, y - ry), (x + rx, y + ry)], fill=n["color"], outline=(90, 95, 105), width=2 * s)
        draw.text((x, y), n["label"], font=fonts["node"], fill=COLOR_TEXT, anchor="mm")

    for lx, ly, op in label_info:
        draw.text(
            (lx, ly), op, fill=COLOR_TEXT, font=fonts["op"],
            anchor="mm", stroke_width=3 * s, stroke_fill=COLOR_BG,
        )


def render_genotype_image(genotype, save_path):
    """
    把genotype渲染为PNG并保存
    :param genotype: dict, 结构与 genotype_to_dict 输出一致(normal/reduce/normal_concat/reduce_concat)
    :param save_path: 输出PNG的绝对路径
    """
    if not genotype or not (genotype.get("normal") or genotype.get("reduce")):
        raise ValueError("genotype为空, 无法渲染架构图")
    s = SS
    width = (MARGIN * 3 + CELL_W * 2) * s
    height = (MARGIN * 2 + CELL_H) * s
    img = Image.new("RGB", (width, height), COLOR_BG)
    draw = ImageDraw.Draw(img)
    fonts = {"title": _font(22 * s), "node": _font(16 * s), "op": _font(13 * s)}
    cells = [
        ("Normal Cell", genotype.get("normal") or [], genotype.get("normal_concat") or []),
        ("Reduction Cell", genotype.get("reduce") or [], genotype.get("reduce_concat") or []),
    ]
    for ci, (title, edges, concat) in enumerate(cells):
        bx = MARGIN * s + ci * (CELL_W + MARGIN) * s
        _draw_cell(draw, bx, MARGIN * s, s, title, edges, concat, fonts)
    img = img.resize((width // s, height // s), Image.LANCZOS)
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    img.save(save_path)


def render_task_arch_image(task_id, genotype):
    """渲染并保存到 media/nas/arch/task_<id>.png, 返回相对路径(存入NasResult.arch_image)"""
    rel = f"nas/arch/task_{task_id}.png"
    render_genotype_image(genotype, os.path.join(settings.MEDIA_ROOT, rel))
    return rel
