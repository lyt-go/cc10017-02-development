"""项目登记领域服务"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ProjectRegisterService(BaseModuleService):
    MODULE = "project_register"
    ENTITY = "勘察项目"
    LIST_FIELDS = ["项目编号", "项目名称", "工程地点", "勘察阶段", "建设单位", "项目负责人", "登记日期", "备注说明"]
    REQUIRED_FIELDS = ["项目编号", "项目名称", "工程地点"]
    STATUS_ORDER = ["待立项", "已立项", "勘察中", "已结题"]
    ACTION_RULES = {"确认立项": "已立项", "启动勘察": "勘察中", "结题归档": "已结题"}
    NEGATIVE_ACTIONS = []