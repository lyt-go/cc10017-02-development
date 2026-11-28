"""样品领取路由：按项目和交接箱查领取单、逐件扫录封条、室内试验核销。"""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.schemas import ActionResult, LabRegisterPayload, ReceiptSubmitPayload
from app.services.lab_test import LabTestService
from app.services.sample_receipt import sample_receipt_service

router = APIRouter(prefix="/api/sample-receipt", tags=["样品领取"])


@router.get("/boxes")
def list_handover_boxes(
    project_id: str = Query(default="", description="按项目编号过滤"),
    keyword: str = Query(default="", description="按交接箱编号检索"),
) -> dict[str, object]:
    """按项目和交接箱查看样品领取单及领取进度。"""
    items = sample_receipt_service.list_boxes(project_id=project_id, keyword=keyword)
    return {"items": items, "total": len(items)}


@router.get("/boxes/{box_code}")
def get_handover_box(box_code: str) -> dict[str, object]:
    """交接箱查询：逐件核对结果，并从已领土样追溯到消耗它的试验单。"""
    try:
        return sample_receipt_service.get_box_detail(box_code)
    except KeyError as exc:
        return {"ok": False, "message": str(exc), "items": []}


@router.post("/submit", response_model=ActionResult)
def submit_receipt(payload: ReceiptSubmitPayload) -> ActionResult:
    """登记本次实际收到的样品（可一次提交多件）。"""
    raw = payload.model_dump()
    raw["lines"] = [line.model_dump() for line in payload.lines]
    result = sample_receipt_service.submit_receipt(raw)
    return ActionResult(
        ok=bool(result.get("ok")),
        message=result.get("message", ""),
        entry=None if result.get("ok") is False else {
            key: value
            for key, value in result.items()
            if key not in ("ok", "message")
        },
    )


@router.post("/lab-test/register", response_model=ActionResult)
def register_lab_test(payload: LabRegisterPayload) -> ActionResult:
    """室内试验登记：核销实物件号，返回试验记录编号。"""
    result = LabTestService().register_test(payload.model_dump())
    return ActionResult(
        ok=bool(result.get("ok")),
        message=result.get("message", ""),
        entry=None if result.get("ok") is False else {
            key: value
            for key, value in result.items()
            if key not in ("ok", "message")
        },
    )
