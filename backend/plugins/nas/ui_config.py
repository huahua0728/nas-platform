NAS_TOP_PATH = '/nas'
LOG_TOP_PATH = '/log'
OPERATION_LOG_PATH = '/operationLog'
SITE_TITLE = 'NAS算法平台'
TITLE_CONFIG_KEYS = ('site_title', 'web_title')

# NAS平台菜单定义, parent_path为None表示顶层菜单
NAS_MENU_SPEC = [
    dict(name='NAS平台', web_path='/nas', is_catalog=True, icon='iconfont icon-system', sort=100, parent_path=None),
    dict(name='工作台', web_path='/nasDashboard', component='nas/dashboard/index', component_name='nasDashboard',
         icon='iconfont icon-shouye', sort=0, parent_path='/nas'),
    dict(name='任务管理', web_path='/nasTask', component='nas/task/index', component_name='nasTask',
         icon='iconfont icon-caijian', sort=1, parent_path='/nas'),
    dict(name='算法管理', web_path='/nasAlgorithm', component='nas/algorithm/index', component_name='nasAlgorithm',
         icon='iconfont icon-dict', sort=2, parent_path='/nas'),
    dict(name='数据集管理', web_path='/nasDataset', component='nas/dataset/index', component_name='nasDataset',
         icon='iconfont icon-icon-', sort=3, parent_path='/nas'),
]


def ensure_nas_menus(Menu):
    """幂等创建NAS平台菜单(按web_path匹配, 已存在则更新)"""
    for spec in NAS_MENU_SPEC:
        spec = dict(spec)
        parent_path = spec.pop('parent_path')
        parent = Menu.objects.filter(web_path=parent_path).first() if parent_path else None
        Menu.objects.update_or_create(web_path=spec['web_path'], defaults=dict(spec, parent=parent))


def apply_ui_customization(Menu, SystemConfig):
    """
    应用NAS平台UI定制, 幂等可重复执行:
    1. 侧边栏保留 NAS平台 + 日志管理/操作日志, 其余菜单隐藏
    2. 站点标题(侧边栏logo/登录页)改为NAS算法平台
    传入模型类以兼容数据迁移的历史模型与管理命令的当前模型
    """
    menus = list(Menu.objects.all())
    parent_map = {m.id: m.parent_id for m in menus}

    def top_id(menu_id):
        # 沿父链向上找到顶层菜单id
        while parent_map.get(menu_id):
            menu_id = parent_map[menu_id]
        return menu_id

    nas_top_ids = {m.id for m in menus if m.parent_id is None and m.web_path == NAS_TOP_PATH}
    log_top_ids = {m.id for m in menus if m.parent_id is None and m.web_path == LOG_TOP_PATH}

    visible_count = 0
    for m in menus:
        tid = top_id(m.id)
        if tid in nas_top_ids:
            keep = True
        elif tid in log_top_ids:
            keep = m.web_path in (LOG_TOP_PATH, OPERATION_LOG_PATH)
        else:
            keep = False
        m.visible = keep
        m.save(update_fields=['visible'])
        visible_count += int(keep)

    # value是JSONField, ORM写入时自动JSON编码, 这里传原始字符串即可
    # bulk update 不触发 save 信号, 需手动刷新 dispatch 缓存
    SystemConfig.objects.filter(key__in=TITLE_CONFIG_KEYS).update(value=SITE_TITLE)
    from application import dispatch

    dispatch.refresh_system_config()
    return {'hidden': len(menus) - visible_count, 'title': SITE_TITLE}


def init_nas_ui(Menu, SystemConfig):
    """新环境一键初始化: 创建NAS菜单 + 应用UI定制"""
    from dvadmin.system.models import ApiWhiteList, MenuButton, Role, RoleMenuButtonPermission
    from nas.permissions import ensure_operation_log_api_whitelist, ensure_operation_log_permissions

    ensure_nas_menus(Menu)
    ensure_operation_log_api_whitelist(ApiWhiteList)
    ensure_operation_log_permissions(Role, MenuButton, RoleMenuButtonPermission, data_range=3)
    return apply_ui_customization(Menu, SystemConfig)
