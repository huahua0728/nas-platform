# -*- coding: utf-8 -*-
"""
NAS算法平台-插件配置
注册 app 与路由到主工程
"""
from application import settings

# ================================================= #
# ***************** 插件配置区开始 *******************
# ================================================= #
# 路由配置
plugins_url_patterns = [
    {"re_path": r"api/nas/", "include": "nas.urls"},
]
# app 配置
apps = ["nas"]
# ================================================= #
# ******************* 插件配置区结束 *****************
# ================================================= #
# 注册路由
settings.PLUGINS_URL_PATTERNS += plugins_url_patterns
# 注册app
settings.INSTALLED_APPS += [app for app in apps if app not in settings.INSTALLED_APPS]
