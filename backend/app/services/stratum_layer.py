"""地层划分领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class StratumLayerService(BaseModuleService):
    MODULE = "stratum_layer"
    ENTITY = "地层记录"
    LIST_FIELDS = ["所属钻孔", "层序编号", "层底深度(m)", "岩土名称", "颜色描述", "包含物", "记录人", "备注说明"]
    REQUIRED_FIELDS = ["所属钻孔", "层序编号", "层底深度(m)"]
    STATUS_ORDER = ["待划分", "已划分", "已复核", "有争议"]
    ACTION_RULES = {"确认分层": "已划分", "提交复核": "已复核", "标记争议": "有争议"}
    NEGATIVE_ACTIONS = []