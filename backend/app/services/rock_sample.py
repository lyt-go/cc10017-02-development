"""岩样鉴定领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RockSampleService(BaseModuleService):
    MODULE = "rock_sample"
    ENTITY = "岩样档案"
    LIST_FIELDS = ["岩样编号", "取样钻孔", "岩石名称", "风化程度", "RQD指标", "鉴定人", "鉴定日期", "备注说明"]
    REQUIRED_FIELDS = ["岩样编号", "取样钻孔", "岩石名称"]
    STATUS_ORDER = ["待鉴定", "已鉴定", "已复核", "需补充"]
    ACTION_RULES = {"确认鉴定": "已鉴定", "提交复核": "已复核", "补充信息": "需补充"}
    NEGATIVE_ACTIONS = []