# -*- coding: utf-8 -*-
"""图像分类内置数据集(CIFAR / MNIST / SVHN / Fashion-MNIST 等)"""
import torchvision.datasets as dset
import torchvision.transforms as transforms

from .constants import (
    CIFAR_MEAN,
    CIFAR_STD,
    FASHION_MNIST_MEAN,
    FASHION_MNIST_STD,
    MNIST_MEAN,
    MNIST_STD,
    STL10_MEAN,
    STL10_STD,
    SVHN_MEAN,
    SVHN_STD,
)
from .transforms import Cutout
from .registry import register_dataset


def _build_cifar10_search(root, params):
    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    if params.get("cutout", True):
        train_transform.transforms.append(Cutout(params.get("cutout_length", 16)))
    valid_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    train_data = dset.CIFAR10(root=root, train=True, download=True, transform=train_transform)
    valid_data = dset.CIFAR10(root=root, train=True, download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_cifar100_search(root, params):
    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    if params.get("cutout", True):
        train_transform.transforms.append(Cutout(params.get("cutout_length", 16)))
    valid_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    train_data = dset.CIFAR100(root=root, train=True, download=True, transform=train_transform)
    valid_data = dset.CIFAR100(root=root, train=True, download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_mnist_search(root, params):
    base_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(MNIST_MEAN, MNIST_STD),
    ])
    train_data = dset.MNIST(root=root, train=True, download=True, transform=base_transform)
    valid_data = dset.MNIST(root=root, train=True, download=True, transform=base_transform)
    return train_data, valid_data, 1


def _build_cifar10_eval(root, params):
    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    if params.get("cutout", True):
        train_transform.transforms.append(Cutout(16))
    valid_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    train_data = dset.CIFAR10(root=root, train=True, download=True, transform=train_transform)
    valid_data = dset.CIFAR10(root=root, train=False, download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_cifar100_eval(root, params):
    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    if params.get("cutout", True):
        train_transform.transforms.append(Cutout(16))
    valid_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    train_data = dset.CIFAR100(root=root, train=True, download=True, transform=train_transform)
    valid_data = dset.CIFAR100(root=root, train=False, download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_mnist_eval(root, params):
    base_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(MNIST_MEAN, MNIST_STD),
    ])
    train_data = dset.MNIST(root=root, train=True, download=True, transform=base_transform)
    valid_data = dset.MNIST(root=root, train=False, download=True, transform=base_transform)
    return train_data, valid_data, 1


def _build_fashion_mnist_search(root, params):
    base_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(FASHION_MNIST_MEAN, FASHION_MNIST_STD),
    ])
    train_data = dset.FashionMNIST(root=root, train=True, download=True, transform=base_transform)
    valid_data = dset.FashionMNIST(root=root, train=True, download=True, transform=base_transform)
    return train_data, valid_data, 1


def _build_fashion_mnist_eval(root, params):
    base_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(FASHION_MNIST_MEAN, FASHION_MNIST_STD),
    ])
    train_data = dset.FashionMNIST(root=root, train=True, download=True, transform=base_transform)
    valid_data = dset.FashionMNIST(root=root, train=False, download=True, transform=base_transform)
    return train_data, valid_data, 1


def _build_svhn_search(root, params):
    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.ToTensor(),
        transforms.Normalize(SVHN_MEAN, SVHN_STD),
    ])
    valid_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(SVHN_MEAN, SVHN_STD),
    ])
    train_data = dset.SVHN(root=root, split="train", download=True, transform=train_transform)
    valid_data = dset.SVHN(root=root, split="train", download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_svhn_eval(root, params):
    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.ToTensor(),
        transforms.Normalize(SVHN_MEAN, SVHN_STD),
    ])
    valid_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(SVHN_MEAN, SVHN_STD),
    ])
    train_data = dset.SVHN(root=root, split="train", download=True, transform=train_transform)
    valid_data = dset.SVHN(root=root, split="test", download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _stl10_transforms(params, *, augment):
    cutout_len = int(params.get("cutout_length", 8))
    if augment:
        train_transform = transforms.Compose([
            transforms.RandomCrop(96, padding=4),
            transforms.RandomHorizontalFlip(),
            transforms.ToTensor(),
            transforms.Normalize(STL10_MEAN, STL10_STD),
        ])
        if params.get("cutout", True):
            train_transform.transforms.append(Cutout(cutout_len))
        return train_transform
    return transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(STL10_MEAN, STL10_STD),
    ])


def _build_stl10_search(root, params):
    train_transform = _stl10_transforms(params, augment=True)
    valid_transform = _stl10_transforms(params, augment=False)
    train_data = dset.STL10(root=root, split="train", download=True, transform=train_transform)
    valid_data = dset.STL10(root=root, split="train", download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_stl10_eval(root, params):
    train_transform = _stl10_transforms(params, augment=True)
    valid_transform = _stl10_transforms(params, augment=False)
    train_data = dset.STL10(root=root, split="train", download=True, transform=train_transform)
    valid_data = dset.STL10(root=root, split="test", download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_emnist_search(root, params, dataset_meta=None):
    split = (dataset_meta or {}).get("emnist_split") or params.get("emnist_split") or "balanced"
    base_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(MNIST_MEAN, MNIST_STD),
    ])
    train_data = dset.EMNIST(root=root, split=split, train=True, download=True, transform=base_transform)
    valid_data = dset.EMNIST(root=root, split=split, train=True, download=True, transform=base_transform)
    return train_data, valid_data, 1


def _build_emnist_eval(root, params, dataset_meta=None):
    split = (dataset_meta or {}).get("emnist_split") or params.get("emnist_split") or "balanced"
    base_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(MNIST_MEAN, MNIST_STD),
    ])
    train_data = dset.EMNIST(root=root, split=split, train=True, download=True, transform=base_transform)
    valid_data = dset.EMNIST(root=root, split=split, train=False, download=True, transform=base_transform)
    return train_data, valid_data, 1


def _build_kmnist_search(root, params):
    base_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(MNIST_MEAN, MNIST_STD),
    ])
    train_data = dset.KMNIST(root=root, train=True, download=True, transform=base_transform)
    valid_data = dset.KMNIST(root=root, train=True, download=True, transform=base_transform)
    return train_data, valid_data, 1


def _build_kmnist_eval(root, params):
    base_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(MNIST_MEAN, MNIST_STD),
    ])
    train_data = dset.KMNIST(root=root, train=True, download=True, transform=base_transform)
    valid_data = dset.KMNIST(root=root, train=False, download=True, transform=base_transform)
    return train_data, valid_data, 1


def register_builtin_datasets():
    register_dataset("cifar10", _build_cifar10_search, _build_cifar10_eval)
    register_dataset("cifar100", _build_cifar100_search, _build_cifar100_eval)
    register_dataset("mnist", _build_mnist_search, _build_mnist_eval)
    register_dataset("fashion_mnist", _build_fashion_mnist_search, _build_fashion_mnist_eval)
    register_dataset("svhn", _build_svhn_search, _build_svhn_eval)
    register_dataset("stl10", _build_stl10_search, _build_stl10_eval)
    register_dataset("emnist", _build_emnist_search, _build_emnist_eval)
    register_dataset("kmnist", _build_kmnist_search, _build_kmnist_eval)
