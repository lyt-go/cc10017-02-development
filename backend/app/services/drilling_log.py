"""钻探日志领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DrillingLogService(BaseModuleService):
    MODULE = "drilling_log"
    ENTITY = "钻探记录"
    LIST_FIELDS = ["钻孔编号", "钻进回次", "进尺深度(m)", "岩芯采取率(%)", "钻进异常", "记录人", "记录时间", "备注说明"]
    REQUIRED_FIELDS = ["钻孔编号", "钻进回次", "进尺深度(m)"]
    STATUS_ORDER = ["待填写", "已填写", "已审阅", "需补充"]
    ACTION_RULES = {"提交日志": "已填写", "审阅通过": "已审阅", "退回补充": "需补充"}
    NEGATIVE_ACTIONS = []