"""原位测试领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class InSituTestService(BaseModuleService):
    MODULE = "in_situ_test"
    ENTITY = "测试记录"
    LIST_FIELDS = ["测试编号", "测试钻孔", "测试类型", "测试深度(m)", "测试结果", "操作人", "测试日期", "备注说明"]
    REQUIRED_FIELDS = ["测试编号", "测试钻孔", "测试类型"]
    STATUS_ORDER = ["待测试", "已测试", "已记录", "异常数据"]
    ACTION_RULES = {"开始测试": "已测试", "记录数据": "已记录", "标记异常": "异常数据"}
    NEGATIVE_ACTIONS = []