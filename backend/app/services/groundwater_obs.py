"""水文观测领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class GroundwaterObsService(BaseModuleService):
    MODULE = "groundwater_obs"
    ENTITY = "水文记录"
    LIST_FIELDS = ["钻孔编号", "初见水位(m)", "稳定水位(m)", "观测日期", "水温(℃)", "观测人", "水位状态", "备注说明"]
    REQUIRED_FIELDS = ["钻孔编号", "初见水位(m)", "稳定水位(m)"]
    STATUS_ORDER = ["待观测", "已观测", "已确认", "异常水位"]
    ACTION_RULES = {"确认记录": "已观测", "复测水位": "已确认", "标记异常": "异常水位"}
    NEGATIVE_ACTIONS = []