"""钻孔记录领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BoreholeRecordService(BaseModuleService):
    MODULE = "borehole_record"
    ENTITY = "钻孔档案"
    LIST_FIELDS = ["钻孔编号", "所属项目", "钻孔深度(m)", "孔口标高(m)", "地下水水位(m)", "钻探日期", "钻机型号", "备注说明"]
    REQUIRED_FIELDS = ["钻孔编号", "所属项目", "钻孔深度(m)"]
    STATUS_ORDER = ["待开孔", "钻进中", "已终孔", "已封孔"]
    ACTION_RULES = {"开始钻进": "钻进中", "确认终孔": "已终孔", "执行封孔": "已封孔"}
    NEGATIVE_ACTIONS = []