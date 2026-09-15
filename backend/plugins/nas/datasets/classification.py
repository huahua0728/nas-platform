# -*- coding: utf-8 -*-
"""图像分类内置数据集(CIFAR-10 / CIFAR-100 / MNIST)"""
import torchvision.datasets as dset
import torchvision.transforms as transforms

from .constants import CIFAR_MEAN, CIFAR_STD, MNIST_MEAN, MNIST_STD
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


def register_builtin_datasets():
    register_dataset("cifar10", _build_cifar10_search, _build_cifar10_eval)
    register_dataset("cifar100", _build_cifar100_search, _build_cifar100_eval)
    register_dataset("mnist", _build_mnist_search, _build_mnist_eval)
