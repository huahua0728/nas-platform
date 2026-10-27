# -*- coding: utf-8 -*-
"""
NAS算法平台-路由
"""
from django.urls import path
from rest_framework import routers

from nas.stream import nas_task_stream
from nas.views import (
    NasAlgorithmViewSet,
    NasDatasetViewSet,
    NasExperimentGroupViewSet,
    NasMetricViewSet,
    NasResultViewSet,
    NasTaskViewSet,
)

nas_url = routers.SimpleRouter()
nas_url.register(r"algorithm", NasAlgorithmViewSet)
nas_url.register(r"dataset", NasDatasetViewSet)
nas_url.register(r"experiment", NasExperimentGroupViewSet)
nas_url.register(r"task", NasTaskViewSet)
nas_url.register(r"metric", NasMetricViewSet)
nas_url.register(r"result", NasResultViewSet)

urlpatterns = [
    path("task/stream/", nas_task_stream, name="nas-task-stream"),
]
urlpatterns += nas_url.urls
