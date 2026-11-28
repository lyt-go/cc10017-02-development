"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None


class ReceiptLinePayload(BaseModel):
    实物件号: str
    扫录封条号: str
    领取结果: str | None = None
    样品编号: str | None = None
    差异说明: str | None = None


class ReceiptSubmitPayload(BaseModel):
    交接箱编号: str
    领样人: str
    lines: list[ReceiptLinePayload] = Field(default_factory=list)


class LabRegisterPayload(BaseModel):
    实物件号: str
    试验项目: str
    试验人: str
    试验方法: str | None = "GB/T 50123"
    试验编号: str | None = None
