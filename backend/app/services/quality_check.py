"""质量审查领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class QualityCheckService(BaseModuleService):
    MODULE = "quality_check"
    ENTITY = "审查记录"
    LIST_FIELDS = ["审查对象", "审查类型", "审查标准", "审查结论", "不符合项", "审查人", "审查日期", "备注说明"]
    REQUIRED_FIELDS = ["审查对象", "审查类型", "审查标准"]
    STATUS_ORDER = ["待审查", "审查中", "已通过", "需整改"]
    ACTION_RULES = {"开始审查": "审查中", "签署意见": "已通过", "退回整改": "需整改"}
    NEGATIVE_ACTIONS = []