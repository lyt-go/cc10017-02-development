"""室内试验领域服务"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService


class LabTestService(BaseModuleService):
    MODULE = "lab_test"
    ENTITY = "试验记录"
    LIST_FIELDS = ["试验编号", "样品编号", "试验项目", "试验方法", "试验结果", "试验人", "试验日期", "备注说明"]
    REQUIRED_FIELDS = ["试验编号", "样品编号", "试验项目"]
    STATUS_ORDER = ["待试验", "试验中", "已报告", "需重做"]
    ACTION_RULES = {"开始试验": "试验中", "提交报告": "已报告", "申请重做": "需重做"}
    NEGATIVE_ACTIONS = []

    def register_test(self, payload: dict[str, Any]) -> dict[str, Any]:
        """室内试验登记：根据样品领取单核销实物件号并返回试验记录编号。

        领域判断（生效领用、封条差异、重复核销）统一在样品领取服务内完成，
        这里只做转发，避免两处各自维护一套核销规则。
        """
        from app.services.sample_receipt import sample_receipt_service

        return sample_receipt_service.register_lab_test(payload)
