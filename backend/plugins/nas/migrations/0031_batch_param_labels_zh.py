# -*- coding: utf-8 -*-
"""统一 max_batches / valid_max_batches 参数中文标签(去掉英文 batch)"""
from django.db import migrations

MAX_BATCHES_LABEL = "每轮最大批数"
VALID_MAX_BATCHES_LABEL = "验证每步最大批数"

OLD_MAX_BATCHES_LABELS = frozenset({"每轮最大batch数", "每轮最大 batch 数"})
OLD_VALID_MAX_BATCHES_LABELS = frozenset({"验证每步最大batch数", "验证 batch 上限"})

MAX_BATCHES_TEXT_PATCHES = (
    ("留空=与训练 max_batches 相同", "留空=与每轮最大批数相同"),
    ("留空=回退 max_batches", "留空=回退每轮最大批数"),
)
VALID_MAX_BATCHES_HELPER = (
    "仅限制预热 probe 与采样步在验证集上的 batch 数; 训练仍用 max_batches",
    "仅限制预热 probe 与采样步在验证集上的批数; 训练仍用每轮最大批数",
)
VALID_MAX_BATCHES_HELPER_RE = (
    "架构评估阶段验证集 batch 上限, 加速 CPU 验证",
    "架构评估阶段验证集批数上限, 加速 CPU 验证",
)


def _apply_text_patches(text, patches):
    if not isinstance(text, str):
        return text, False
    for old, new in patches:
        if old in text:
            return text.replace(old, new), True
    return text, False


def _patch_field(field, key):
    if not isinstance(field, dict):
        return field, False
    merged = dict(field)
    changed = False
    if key == "max_batches":
        if merged.get("label") in OLD_MAX_BATCHES_LABELS or merged.get("label") != MAX_BATCHES_LABEL:
            merged["label"] = MAX_BATCHES_LABEL
            changed = True
    elif key == "valid_max_batches":
        if merged.get("label") in OLD_VALID_MAX_BATCHES_LABELS or merged.get("label") != VALID_MAX_BATCHES_LABEL:
            merged["label"] = VALID_MAX_BATCHES_LABEL
            changed = True
        for attr, patches in (("placeholder", MAX_BATCHES_TEXT_PATCHES),):
            if attr in merged:
                new_text, patched = _apply_text_patches(merged[attr], patches)
                if patched:
                    merged[attr] = new_text
                    changed = True
        for old_helper, new_helper in (VALID_MAX_BATCHES_HELPER, VALID_MAX_BATCHES_HELPER_RE):
            if merged.get("helper") == old_helper:
                merged["helper"] = new_helper
                changed = True
    else:
        return field, False

    for attr in ("placeholder", "helper", "help"):
        if attr not in merged:
            continue
        new_text, patched = _apply_text_patches(merged[attr], MAX_BATCHES_TEXT_PATCHES)
        if patched:
            merged[attr] = new_text
            changed = True
    return merged, changed


def _patch_schema(schema):
    if not schema:
        return schema, False
    next_schema = dict(schema)
    changed = False
    for key in ("max_batches", "valid_max_batches"):
        if key not in next_schema:
            continue
        patched, field_changed = _patch_field(next_schema[key], key)
        if field_changed:
            next_schema[key] = patched
            changed = True
    return next_schema, changed


def _patch_algorithm_labels(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    for algo in NasAlgorithm.objects.all():
        updates = {}
        for attr in ("params_schema", "retrain_params_schema"):
            patched, changed = _patch_schema(getattr(algo, attr) or {})
            if changed:
                updates[attr] = patched
        if updates:
            for attr, value in updates.items():
                setattr(algo, attr, value)
            algo.save(update_fields=list(updates.keys()))


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0030_init_svhn_fashion_mnist_tiny_imagenet"),
    ]

    operations = [
        migrations.RunPython(_patch_algorithm_labels, migrations.RunPython.noop),
    ]
