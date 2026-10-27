# -*- coding: utf-8 -*-
"""迁移评估数据集: Food-101 / Oxford-IIIT Pets / DTD (torchvision 自动下载)"""
import torchvision.datasets as dset
import torchvision.transforms as transforms
from torch.utils.data import ConcatDataset

from .constants import IMAGENET1K_MEAN, IMAGENET1K_STD
from .registry import register_dataset


def _resolve_image_size(params, dataset_meta=None, default=224):
    meta = dataset_meta or {}
    return int(meta.get("image_size") or params.get("image_size") or default)


def _build_transfer_transforms(image_size, *, augment):
    if augment:
        return transforms.Compose([
            transforms.RandomResizedCrop(image_size),
            transforms.RandomHorizontalFlip(),
            transforms.ToTensor(),
            transforms.Normalize(IMAGENET1K_MEAN, IMAGENET1K_STD),
        ])
    resize_size = int(image_size * 256 / 224)
    return transforms.Compose([
        transforms.Resize(resize_size),
        transforms.CenterCrop(image_size),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET1K_MEAN, IMAGENET1K_STD),
    ])


def _build_food101_search(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.Food101(root=root, split="train", download=True, transform=train_transform)
    valid_data = dset.Food101(root=root, split="train", download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_food101_eval(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.Food101(root=root, split="train", download=True, transform=train_transform)
    valid_data = dset.Food101(root=root, split="test", download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_oxford_pets_search(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.OxfordIIITPet(
        root=root, split="trainval", target_types="category",
        download=True, transform=train_transform,
    )
    valid_data = dset.OxfordIIITPet(
        root=root, split="trainval", target_types="category",
        download=True, transform=valid_transform,
    )
    return train_data, valid_data, 3


def _build_oxford_pets_eval(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.OxfordIIITPet(
        root=root, split="trainval", target_types="category",
        download=True, transform=train_transform,
    )
    valid_data = dset.OxfordIIITPet(
        root=root, split="test", target_types="category",
        download=True, transform=valid_transform,
    )
    return train_data, valid_data, 3


def _build_dtd_search(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.DTD(root=root, split="train", download=True, transform=train_transform)
    valid_data = dset.DTD(root=root, split="train", download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_dtd_eval(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = ConcatDataset([
        dset.DTD(root=root, split="train", download=True, transform=train_transform),
        dset.DTD(root=root, split="val", download=True, transform=train_transform),
    ])
    valid_data = dset.DTD(root=root, split="test", download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_stanford_cars_search(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.StanfordCars(root=root, split="train", download=True, transform=train_transform)
    valid_data = dset.StanfordCars(root=root, split="train", download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_stanford_cars_eval(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.StanfordCars(root=root, split="train", download=True, transform=train_transform)
    valid_data = dset.StanfordCars(root=root, split="test", download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_fgvc_aircraft_search(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.FGVCAircraft(
        root=root, split="trainval", annotation_level="variant",
        download=True, transform=train_transform,
    )
    valid_data = dset.FGVCAircraft(
        root=root, split="trainval", annotation_level="variant",
        download=True, transform=valid_transform,
    )
    return train_data, valid_data, 3


def _build_fgvc_aircraft_eval(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.FGVCAircraft(
        root=root, split="trainval", annotation_level="variant",
        download=True, transform=train_transform,
    )
    valid_data = dset.FGVCAircraft(
        root=root, split="test", annotation_level="variant",
        download=True, transform=valid_transform,
    )
    return train_data, valid_data, 3


def _build_places365_search(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta, default=256)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.Places365(
        root=root, split="train-standard", small=True,
        download=True, transform=train_transform,
    )
    valid_data = dset.Places365(
        root=root, split="train-standard", small=True,
        download=True, transform=valid_transform,
    )
    return train_data, valid_data, 3


def _build_places365_eval(root, params, dataset_meta=None):
    image_size = _resolve_image_size(params, dataset_meta, default=256)
    train_transform = _build_transfer_transforms(image_size, augment=True)
    valid_transform = _build_transfer_transforms(image_size, augment=False)
    train_data = dset.Places365(
        root=root, split="train-standard", small=True,
        download=True, transform=train_transform,
    )
    valid_data = dset.Places365(
        root=root, split="val", small=True,
        download=True, transform=valid_transform,
    )
    return train_data, valid_data, 3


def register_transfer_datasets():
    register_dataset("food101", _build_food101_search, _build_food101_eval)
    register_dataset("oxford_pets", _build_oxford_pets_search, _build_oxford_pets_eval)
    register_dataset("dtd", _build_dtd_search, _build_dtd_eval)
    register_dataset("stanford_cars", _build_stanford_cars_search, _build_stanford_cars_eval)
    register_dataset("fgvc_aircraft", _build_fgvc_aircraft_search, _build_fgvc_aircraft_eval)
    register_dataset("places365", _build_places365_search, _build_places365_eval)
