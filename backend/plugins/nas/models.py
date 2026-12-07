# -*- coding: utf-8 -*-
"""
NAS算法平台-数据模型
算法注册 / 数据集 / 任务(历史记录) / 每轮指标 / 最终结果
"""
from django.db import models

from application import settings
from dvadmin.utils.models import CoreModel

table_prefix = settings.TABLE_PREFIX  # 数据库表名前缀


class NasAlgorithm(CoreModel):
    """算法注册表: 每个NAS算法一条记录, params_schema 供前端动态渲染参数表单"""

    CATEGORY_CHOICES = (
        ("differentiable", "可微分搜索"),
        ("evolutionary", "进化搜索"),
        ("bayesian", "贝叶斯优化"),
        ("predictor", "预测器搜索"),
        ("one_shot", "一次性/超网"),
        ("reinforcement", "强化学习"),
        ("zero_cost", "零成本代理"),
        ("other", "其他"),
    )

    name = models.CharField(max_length=64, verbose_name="算法名称", help_text="算法名称, 如 DARTS")
    code = models.CharField(max_length=64, unique=True, verbose_name="算法标识", help_text="唯一标识, 如 darts")
    category = models.CharField(
        max_length=32, choices=CATEGORY_CHOICES, default="differentiable", verbose_name="算法类别"
    )
    paper = models.CharField(max_length=255, null=True, blank=True, verbose_name="论文", help_text="论文标题/出处")
    framework = models.CharField(max_length=32, default="pytorch", verbose_name="深度学习框架")
    params_schema = models.JSONField(default=dict, verbose_name="参数定义", help_text="JSON Schema, 前端据此动态渲染参数表单")
    default_params = models.JSONField(default=dict, verbose_name="默认参数")
    retrain_params_schema = models.JSONField(
        default=dict, verbose_name="重训参数定义",
        help_text="重训评估阶段(按搜索出的架构从头训练)的参数定义, 前端据此动态渲染表单",
    )
    entry = models.CharField(max_length=255, null=True, blank=True, verbose_name="入口脚本", help_text="算法训练入口模块路径")
    supported_task_types = models.JSONField(
        default=list, blank=True, verbose_name="支持的任务类型",
        help_text="该算法可处理的数据集任务类型, 如 [\"classification\"]; 为空表示不限制",
    )
    capabilities = models.JSONField(
        default=dict, blank=True, verbose_name="算法能力",
        help_text="phases/features/presets/result_type, 供前端与调度层判断重训/架构图等",
    )
    status = models.BooleanField(default=True, verbose_name="是否启用")

    class Meta:
        db_table = table_prefix + "nas_algorithm"
        verbose_name = "NAS算法"
        verbose_name_plural = verbose_name
        ordering = ["-create_datetime"]

    def __str__(self):
        return f"{self.name}({self.code})"


class NasDataset(CoreModel):
    """数据集管理: 记录数据集存放位置与基本信息"""

    TASK_TYPE_CHOICES = (
        ("classification", "图像分类"),
        ("detection", "目标检测"),
        ("segmentation", "图像分割"),
        ("other", "其他"),
    )

    name = models.CharField(max_length=64, verbose_name="数据集名称", help_text="如 CIFAR-10")
    code = models.CharField(max_length=64, unique=True, verbose_name="数据集标识", help_text="唯一标识, 如 cifar10")
    task_type = models.CharField(
        max_length=32, choices=TASK_TYPE_CHOICES, default="classification", verbose_name="任务类型"
    )
    path = models.CharField(max_length=500, null=True, blank=True, verbose_name="数据路径", help_text="数据集本地存放路径")
    num_classes = models.IntegerField(default=10, verbose_name="类别数")
    image_size = models.IntegerField(default=32, verbose_name="图像尺寸", help_text="输入图像边长(像素)")
    status = models.BooleanField(default=True, verbose_name="是否启用")

    class Meta:
        db_table = table_prefix + "nas_dataset"
        verbose_name = "NAS数据集"
        verbose_name_plural = verbose_name
        ordering = ["-create_datetime"]

    def __str__(self):
        return f"{self.name}({self.code})"


class NasExperimentGroup(CoreModel):
    """实验组: 同一配置多 seed 批量任务, 便于统计 mean±std"""

    STATUS_CHOICES = (
        ("pending", "待提交"),
        ("running", "进行中"),
        ("success", "全部成功"),
        ("partial", "部分成功"),
        ("failed", "失败"),
    )

    name = models.CharField(max_length=100, verbose_name="实验组名称")
    algorithm = models.ForeignKey(
        to=NasAlgorithm, related_name="experiment_groups", on_delete=models.PROTECT,
        verbose_name="算法", db_constraint=False,
    )
    dataset = models.ForeignKey(
        to=NasDataset, related_name="experiment_groups", on_delete=models.PROTECT,
        verbose_name="数据集", db_constraint=False,
    )
    params = models.JSONField(default=dict, verbose_name="搜索参数")
    retrain_params = models.JSONField(default=dict, blank=True, verbose_name="重训参数")
    seeds = models.JSONField(default=list, verbose_name="随机种子列表", help_text="如 [1,2,3]")
    auto_retrain = models.BooleanField(default=False, verbose_name="搜索完成后自动重训")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending", verbose_name="状态")
    notes = models.TextField(null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = table_prefix + "nas_experiment_group"
        verbose_name = "NAS实验组"
        verbose_name_plural = verbose_name
        ordering = ["-create_datetime"]

    def __str__(self):
        return self.name


class NasTask(CoreModel):
    """搜索任务: 一次 算法+数据集+参数 的训练记录, 即历史数据存储"""

    STATUS_CHOICES = (
        ("pending", "排队中"),
        ("running", "运行中"),
        ("success", "成功"),
        ("failed", "失败"),
        ("cancelled", "已取消"),
    )
    PHASE_CHOICES = (
        ("search", "架构搜索"),
        ("retrain", "重训评估"),
    )

    task_name = models.CharField(max_length=100, verbose_name="任务名称")
    experiment_group = models.ForeignKey(
        to="NasExperimentGroup", related_name="tasks", null=True, blank=True,
        on_delete=models.SET_NULL, verbose_name="所属实验组", db_constraint=False,
    )
    seed = models.IntegerField(null=True, blank=True, verbose_name="随机种子")
    algorithm = models.ForeignKey(
        to=NasAlgorithm, related_name="tasks", on_delete=models.PROTECT, verbose_name="算法", db_constraint=False
    )
    dataset = models.ForeignKey(
        to=NasDataset, related_name="tasks", on_delete=models.PROTECT, verbose_name="数据集", db_constraint=False
    )
    params = models.JSONField(default=dict, verbose_name="任务参数", help_text="提交时最终使用的参数")
    retrain_params = models.JSONField(
        default=dict, verbose_name="重训参数", help_text="重训评估阶段提交时最终使用的参数",
    )
    current_phase = models.CharField(
        max_length=20, choices=PHASE_CHOICES, default="search", verbose_name="当前阶段",
        help_text="search=架构搜索 retrain=重训评估",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending", verbose_name="任务状态")
    progress = models.FloatField(default=0, verbose_name="进度(%)", help_text="0-100")
    current_epoch = models.IntegerField(default=0, verbose_name="当前轮次")
    total_epochs = models.IntegerField(default=0, verbose_name="总轮次")
    celery_task_id = models.CharField(max_length=100, null=True, blank=True, verbose_name="Celery任务ID")
    last_heartbeat_time = models.DateTimeField(
        null=True, blank=True, verbose_name="最后心跳时间",
        help_text="训练进程定期上报, 超时未上报则判定为僵尸任务",
    )
    started_time = models.DateTimeField(null=True, blank=True, verbose_name="开始时间")
    finished_time = models.DateTimeField(null=True, blank=True, verbose_name="结束时间")
    error_msg = models.TextField(null=True, blank=True, verbose_name="错误信息")
    log_path = models.CharField(max_length=500, null=True, blank=True, verbose_name="日志文件路径")
    env_snapshot = models.JSONField(
        default=dict, blank=True, verbose_name="环境快照",
        help_text="训练开始时的 Python/PyTorch/CUDA/参数快照, 用于复现",
    )

    class Meta:
        db_table = table_prefix + "nas_task"
        verbose_name = "NAS任务"
        verbose_name_plural = verbose_name
        ordering = ["-create_datetime"]

    def __str__(self):
        return f"{self.task_name}[{self.status}]"


class NasMetric(models.Model):
    """每轮训练指标: 用于前端绘制训练曲线"""

    task = models.ForeignKey(to=NasTask, related_name="metrics", on_delete=models.CASCADE, verbose_name="所属任务")
    phase = models.CharField(
        max_length=20, choices=NasTask.PHASE_CHOICES, default="search", verbose_name="阶段",
        help_text="search=架构搜索 retrain=重训评估",
    )
    epoch = models.IntegerField(verbose_name="轮次")
    train_loss = models.FloatField(null=True, blank=True, verbose_name="训练损失")
    train_acc = models.FloatField(null=True, blank=True, verbose_name="训练准确率(%)")
    val_loss = models.FloatField(null=True, blank=True, verbose_name="验证损失")
    val_acc = models.FloatField(null=True, blank=True, verbose_name="验证准确率(%)")
    extra = models.JSONField(null=True, blank=True, verbose_name="扩展指标", help_text="其他指标, 如架构损失/参数量等")
    create_datetime = models.DateTimeField(auto_now_add=True, verbose_name="记录时间")

    class Meta:
        db_table = table_prefix + "nas_metric"
        verbose_name = "NAS训练指标"
        verbose_name_plural = verbose_name
        ordering = ["task", "phase", "epoch"]
        unique_together = ("task", "phase", "epoch")

    def __str__(self):
        return f"task{self.task_id}-epoch{self.epoch}"


class NasResult(CoreModel):
    """搜索最终结果: 搜到的架构(genotype)与最优指标"""

    task = models.OneToOneField(
        to=NasTask, related_name="result", on_delete=models.CASCADE, verbose_name="所属任务", db_constraint=False
    )
    genotype = models.JSONField(null=True, blank=True, verbose_name="架构(genotype)", help_text="结构化架构描述, 供前端绘制架构图")
    genotype_text = models.TextField(null=True, blank=True, verbose_name="架构文本", help_text="原始genotype字符串")
    result_payload = models.JSONField(
        null=True, blank=True, verbose_name="结构化结果",
        help_text="算法自定义 JSON 结果(非 DARTS 算法使用)",
    )
    result_summary = models.TextField(
        null=True, blank=True, verbose_name="结果摘要",
        help_text="人类可读的结果摘要",
    )
    artifacts = models.JSONField(
        default=dict, blank=True, verbose_name="可视化产物",
        help_text="如 arch_image / onnx 等路径",
    )
    best_acc = models.FloatField(null=True, blank=True, verbose_name="搜索最优准确率(%)")
    best_epoch = models.IntegerField(null=True, blank=True, verbose_name="搜索最优轮次")
    eval_best_acc = models.FloatField(
        null=True, blank=True, verbose_name="重训最优准确率(%)",
        help_text="按搜索出的架构从头重训后的测试集最优准确率",
    )
    eval_best_epoch = models.IntegerField(null=True, blank=True, verbose_name="重训最优轮次")
    params_m = models.FloatField(null=True, blank=True, verbose_name="参数量(M)")
    flops_m = models.FloatField(null=True, blank=True, verbose_name="计算量(MFLOPs)")
    model_path = models.CharField(max_length=500, null=True, blank=True, verbose_name="模型文件路径")
    arch_image = models.CharField(max_length=500, null=True, blank=True, verbose_name="架构可视化图片路径")

    @property
    def is_zero_cost_score(self):
        """零成本代理结果: best_acc 存的是代理分数(非精度), 以 result_payload.score_name 为标识"""
        payload = self.result_payload if isinstance(self.result_payload, dict) else {}
        return bool(payload.get("score_name"))

    class Meta:
        db_table = table_prefix + "nas_result"
        verbose_name = "NAS搜索结果"
        verbose_name_plural = verbose_name
        ordering = ["-create_datetime"]

    def __str__(self):
        return f"result-task{self.task_id}"
