"""数据归档领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DataArchiveService(BaseModuleService):
    MODULE = "data_archive"
    ENTITY = "归档档案"
    LIST_FIELDS = ["归档对象", "归档类型", "数据量(MB)", "归档日期", "保管期限(年)", "归档人", "归档状态", "备注说明"]
    REQUIRED_FIELDS = ["归档对象", "归档类型", "数据量(MB)"]
    STATUS_ORDER = ["待归档", "已归档", "已备份", "已借阅"]
    ACTION_RULES = {"确认归档": "已归档", "执行备份": "已备份", "借阅登记": "已借阅"}
    NEGATIVE_ACTIONS = []