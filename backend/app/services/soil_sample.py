"""土样采集领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SoilSampleService(BaseModuleService):
    MODULE = "soil_sample"
    ENTITY = "土样档案"
    LIST_FIELDS = ["样品编号", "取样钻孔", "取样深度(m)", "样品类型", "取样方法", "取样人", "取样日期", "备注说明"]
    REQUIRED_FIELDS = ["样品编号", "取样钻孔", "取样深度(m)"]
    STATUS_ORDER = ["待取样", "已取样", "已送检", "检测完成"]
    ACTION_RULES = {"登记样品": "已取样", "送检登记": "已送检", "确认结果": "检测完成"}
    NEGATIVE_ACTIONS = []