"""承载力分析领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BearingCapacityService(BaseModuleService):
    MODULE = "bearing_capacity"
    ENTITY = "分析结果"
    LIST_FIELDS = ["分析对象", "持力层深度(m)", "承载力特征值(kPa)", "变形模量(MPa)", "分析依据", "分析人", "分析日期", "备注说明"]
    REQUIRED_FIELDS = ["分析对象", "持力层深度(m)", "承载力特征值(kPa)"]
    STATUS_ORDER = ["待分析", "分析中", "已提交", "已复核"]
    ACTION_RULES = {"开始分析": "分析中", "提交结果": "已提交", "复核通过": "已复核"}
    NEGATIVE_ACTIONS = []