# -*- coding: utf-8 -*-
"""NAS 平台相关权限补全(幂等)"""

OPERATION_LOG_APIS = (
    "/api/system/operation_log/",
    "/api/system/operation_log/{id}/",
)


def ensure_operation_log_api_whitelist(ApiWhiteList):
    """操作日志只读接口加入白名单: 已登录即可访问, 且不做过度的数据权限过滤"""
    created = 0
    for url, method in ((api, 0) for api in OPERATION_LOG_APIS):
        _, was_created = ApiWhiteList.objects.get_or_create(
            url=url,
            method=method,
            defaults={"enable_datasource": False},
        )
        created += int(was_created)
    return created


def ensure_operation_log_permissions(Role, MenuButton, RoleMenuButtonPermission, data_range=3):
    """为所有角色补全操作日志查询/详情接口权限, 避免菜单可见但列表空白"""
    buttons = list(MenuButton.objects.filter(api__in=OPERATION_LOG_APIS))
    if not buttons:
        return 0
    created = 0
    for role in Role.objects.all():
        for button in buttons:
            _, was_created = RoleMenuButtonPermission.objects.get_or_create(
                role=role,
                menu_button=button,
                defaults={"data_range": data_range},
            )
            created += int(was_created)
    return created
