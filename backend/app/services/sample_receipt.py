"""样品领取领域服务。

整箱土样到样后，试验员按「项目 + 交接箱」打开样品领取单，逐件扫录封条并登记
实际收到的样品。核心规则：

1. 每件实物（实物件号）只生效一笔领用：并发提交时靠进程内锁 + 有效件唯一判定，
   重复领用直接拒绝；差异件可在补齐封条后被新记录取代（旧差异记录作废）。
2. 扫录封条必须与送检记录核对：一致才能登记「已领取」；冲突/未识别只能列为
   「差异件」，跳级登记为已领取一律拒绝。
3. 另一工程（所属项目不同）的封条不能用于本箱，按硬错误拒绝。
4. 尚未送检的土样（状态不是「已送检」）只能列差异件，不能登记已领取。
5. 室内试验登记依据样品领取单核销实物件号并生成试验记录；同箱存在未解决的
   封条差异时，不能生成被核销的试验单。
"""
from __future__ import annotations

import threading
from datetime import datetime
from typing import Any

from app.store import store

# 领取结果 / 行状态
OUTCOME_CLAIMED = "已领取"
OUTCOME_DISCREPANCY = "差异件"
LINE_VOID = "已作废"

# 核销状态
WRITE_OFF_DONE = "已核销"
WRITE_OFF_PENDING = "未核销"

# 领取单（表头）状态
RECEIPT_OPEN = "待核对"
RECEIPT_HAS_DIFF = "差异待处理"
RECEIPT_COMPLETE = "已领齐"

# 只有已送检的样品允许登记已领取
CLAIMABLE_SAMPLE_STATUS = "已送检"


class SampleReceiptService:
    """样品领取单与实物核销的领域逻辑，全部写操作在同一把锁内串行化。"""

    MODULE = "sample_receipt"

    def __init__(self) -> None:
        self._lock = threading.RLock()

    # ── 基础查询 ──────────────────────────────────────────────────────────────
    def _boxes(self) -> list[dict[str, Any]]:
        return store.rows("handover_box")

    def _items(self) -> list[dict[str, Any]]:
        return store.rows("handover_item")

    def _receipts(self) -> list[dict[str, Any]]:
        return store.rows("sample_receipt")

    def _lines(self) -> list[dict[str, Any]]:
        return store.rows("sample_receipt_line")

    def _find_box(self, box_code: str) -> dict[str, Any] | None:
        return next((b for b in self._boxes() if b.get("交接箱编号") == box_code), None)

    def _find_item(self, piece_no: str) -> dict[str, Any] | None:
        return next((i for i in self._items() if i.get("实物件号") == piece_no), None)

    def _find_item_by_seal(self, seal_no: str) -> dict[str, Any] | None:
        return next((i for i in self._items() if i.get("送检封条号") == seal_no), None)

    def _find_sample(self, sample_code: str) -> dict[str, Any] | None:
        return next(
            (s for s in store.rows("soil_sample") if s.get("样品编号") == sample_code), None)

    def _active_lines(self, box_id: int | None = None) -> list[dict[str, Any]]:
        lines = [ln for ln in self._lines() if ln.get("active")]
        if box_id is not None:
            lines = [ln for ln in lines if int(ln.get("box_id", 0)) == box_id]
        return lines

    def _claimed_line(self, piece_no: str) -> dict[str, Any] | None:
        """返回某实物件当前生效的「已领取」记录（每件至多一笔）。"""
        return next(
            (ln for ln in self._active_lines()
             if ln.get("实物件号") == piece_no and ln.get("领取结果") == OUTCOME_CLAIMED),
            None,
        )

    def list_boxes(self, project_id: str = "", keyword: str = "") -> list[dict[str, Any]]:
        """按项目和交接箱编号列出交接箱及领取进度。"""
        boxes = list(self._boxes())
        if project_id:
            boxes = [b for b in boxes if b.get("所属项目") == project_id]
        if keyword:
            boxes = [b for b in boxes if keyword.casefold() in str(b.get("交接箱编号", "")).casefold()]
        result = []
        for box in boxes:
            result.append(self._box_summary(box))
        return result

    def _box_summary(self, box: dict[str, Any]) -> dict[str, Any]:
        box_id = int(box["id"])
        items = [i for i in self._items() if int(i.get("box_id", 0)) == box_id]
        active = self._active_lines(box_id)
        claimed = {ln["实物件号"] for ln in active if ln.get("领取结果") == OUTCOME_CLAIMED}
        diff = {ln["实物件号"] for ln in active if ln.get("领取结果") == OUTCOME_DISCREPANCY}
        written_off = sum(1 for ln in active if ln.get("核销状态") == WRITE_OFF_DONE)
        summary = dict(box)
        summary.update({
            "实物件总数": len(items),
            "已领取件数": len(claimed),
            "差异件数": len(diff),
            "已核销件数": written_off,
            "领取单状态": self._receipt_status(box_id, len(items), claimed, diff),
        })
        return summary

    def _receipt_status(
        self, box_id: int, total: int, claimed: set[str], diff: set[str],
    ) -> str:
        if not self._active_lines(box_id):
            return RECEIPT_OPEN
        if diff:
            return RECEIPT_HAS_DIFF
        if total and len(claimed) >= total:
            return RECEIPT_COMPLETE
        return RECEIPT_OPEN

    def get_box_detail(self, box_code: str) -> dict[str, Any]:
        """交接箱查询：从已领土样一路追溯到实际消耗它的试验单。"""
        box = self._find_box(box_code)
        if box is None:
            raise KeyError(f"交接箱 {box_code} 不存在")
        box_id = int(box["id"])
        items = [i for i in self._items() if int(i.get("box_id", 0)) == box_id]
        active = self._active_lines(box_id)
        line_by_piece = {ln["实物件号"]: ln for ln in active}
        detail_items = []
        for item in items:
            piece = item.get("实物件号")
            line = line_by_piece.get(piece)
            entry = dict(item)
            if line is None:
                entry.update({
                    "领取结果": "", "扫录封条号": "", "封条核对结果": "",
                    "核销状态": "", "试验编号": "", "领样人": "",
                })
            else:
                entry.update({
                    "领取结果": line.get("领取结果"),
                    "扫录封条号": line.get("扫录封条号"),
                    "封条核对结果": line.get("封条核对结果"),
                    "核销状态": line.get("核销状态"),
                    "试验编号": line.get("试验编号"),
                    "领样人": line.get("领样人"),
                    "差异说明": line.get("差异说明"),
                })
            detail_items.append(entry)
        claimed = {ln["实物件号"] for ln in active if ln.get("领取结果") == OUTCOME_CLAIMED}
        diff = {ln["实物件号"] for ln in active if ln.get("领取结果") == OUTCOME_DISCREPANCY}
        header = next((r for r in self._receipts() if int(r.get("box_id", 0)) == box_id), None)
        return {
            "box": self._box_summary(box),
            "receipt": header,
            "items": detail_items,
            "consumed_lab_tests": [
                {
                    "实物件号": ln.get("实物件号"),
                    "样品编号": ln.get("样品编号"),
                    "试验编号": ln.get("试验编号"),
                    "核销状态": ln.get("核销状态"),
                }
                for ln in active
                if ln.get("核销状态") == WRITE_OFF_DONE
            ],
            "unresolved_discrepancies": sorted(diff - claimed),
        }

    # ── 领取登记 ──────────────────────────────────────────────────────────────
    def submit_receipt(self, payload: dict[str, Any]) -> dict[str, Any]:
        """提交一次领取（可含多件），返回领取单回执。"""
        box_code = str(payload.get("交接箱编号") or "").strip()
        receiver = str(payload.get("领样人") or "").strip()
        raw_lines = payload.get("lines") or []
        if not box_code:
            return self._fail("缺少交接箱编号")
        if not receiver:
            return self._fail("缺少领样人")
        if not raw_lines:
            return self._fail("本次领取没有任何逐件核对记录")

        with self._lock:
            box = self._find_box(box_code)
            if box is None:
                return self._fail(f"交接箱 {box_code} 不存在")
            box_id = int(box["id"])
            box_project = box.get("所属项目")
            box_items = [i for i in self._items() if int(i.get("box_id", 0)) == box_id]
            piece_index = {i.get("实物件号"): i for i in box_items}

            prepared: list[dict[str, Any]] = []
            for raw in raw_lines:
                prepared_line, error = self._prepare_line(raw, piece_index, box_project)
                if error:
                    return self._fail(error)
                prepared.append(prepared_line)

            # 同一请求内不允许同一件实物重复提交
            seen_pieces = [line["实物件号"] for line in prepared]
            if len(set(seen_pieces)) != len(seen_pieces):
                return self._fail("同一件实物在本次提交中出现多次")

            # 每件实物只生效一笔「已领取」领用
            for line in prepared:
                if line["领取结果"] == OUTCOME_CLAIMED and self._claimed_line(line["实物件号"]):
                    return self._fail(
                        f"实物件 {line['实物件号']} 已存在生效领用，每件实物只生效一笔领用")

            header = self._ensure_receipt(box, receiver)
            for line in prepared:
                self._save_line(line, header, receiver)

            detail = self.get_box_detail(box_code)
            return {
                "ok": True,
                "message": "领取登记成功",
                "领取单号": header["领取单号"],
                "交接箱编号": box_code,
                "领取单状态": detail["box"]["领取单状态"],
                "items": detail["items"],
                "unresolved_discrepancies": detail["unresolved_discrepancies"],
            }

    def _prepare_line(
        self,
        raw: dict[str, Any],
        piece_index: dict[str, dict[str, Any]],
        box_project: str,
    ) -> tuple[dict[str, Any] | None, str]:
        piece_no = str(raw.get("实物件号") or "").strip()
        scanned_seal = str(raw.get("扫录封条号") or "").strip()
        expected_outcome = str(raw.get("领取结果") or "").strip()
        diff_note = str(raw.get("差异说明") or "").strip()
        supplied_sample = str(raw.get("样品编号") or "").strip()

        if not piece_no:
            return None, "缺少实物件号，无法逐件核对"
        if not scanned_seal:
            return None, f"实物件 {piece_no} 缺少扫录封条号"
        item = piece_index.get(piece_no)
        if item is None:
            return None, f"实物件 {piece_no} 不属于本交接箱，不能在本领取单登记"

        sample_code = item.get("样品编号")
        # 同名样品核对：样品编号必须能对上送检项目与钻孔
        sample = self._find_sample(sample_code)
        if sample is None:
            return None, f"样品 {sample_code} 不在送检档案中，无法核对"
        if supplied_sample and supplied_sample != sample_code:
            return None, (
                f"扫录样品编号 {supplied_sample} 与送检记录 {sample_code} 不一致，"
                "同名样品须核对送检项目和钻孔")
        if sample.get("取样钻孔") != item.get("取样钻孔"):
            return None, (
                f"样品 {sample_code} 的钻孔 {sample.get('取样钻孔')} 与送检记录 "
                f"{item.get('取样钻孔')} 冲突，拒绝领用")

        seal_match = scanned_seal == item.get("送检封条号")
        seal_owner = self._find_item_by_seal(scanned_seal)
        # 另一工程的封条不能用于本箱：硬拒绝，连差异件也不允许
        if seal_owner is not None and seal_owner.get("所属项目") != box_project:
            return None, (
                f"封条 {scanned_seal} 属于另一工程（{seal_owner.get('所属项目')}），"
                "不能用于本箱领用")

        if expected_outcome == OUTCOME_CLAIMED:
            if not seal_match:
                return None, (
                    f"实物件 {piece_no} 封条号 {scanned_seal} 与送检记录 "
                    f"{item.get('送检封条号')} 冲突，不能跳级登记为已领取，请列为差异件")
            if sample.get("status") != CLAIMABLE_SAMPLE_STATUS:
                return None, (
                    f"样品 {sample_code} 当前状态为「{sample.get('status')}」，"
                    "尚未送检，不能登记为已领取")
            outcome = OUTCOME_CLAIMED
        elif expected_outcome == OUTCOME_DISCREPANCY:
            outcome = OUTCOME_DISCREPANCY
        else:
            if seal_match and sample.get("status") == CLAIMABLE_SAMPLE_STATUS:
                outcome = OUTCOME_CLAIMED
            else:
                outcome = OUTCOME_DISCREPANCY

        return {
            "box_id": item.get("box_id"),
            "实物件号": piece_no,
            "交接箱编号": item.get("交接箱编号"),
            "样品编号": sample_code,
            "取样钻孔": item.get("取样钻孔"),
            "所属项目": item.get("所属项目"),
            "送检封条号": item.get("送检封条号"),
            "扫录封条号": scanned_seal,
            "封条核对结果": "一致" if seal_match else "不一致",
            "领取结果": outcome,
            "差异说明": diff_note or ("" if seal_match else "扫录封条与送检记录不一致"),
        }, ""

    def _ensure_receipt(self, box: dict[str, Any], receiver: str) -> dict[str, Any]:
        box_id = int(box["id"])
        header = next(
            (r for r in self._receipts() if int(r.get("box_id", 0)) == box_id), None)
        if header is not None:
            header["领样人"] = receiver
            header["更新时间"] = self._now()
            return header
        header = {
            "id": store.next_id("sample_receipt"),
            "status": RECEIPT_OPEN,
            "pending": True,
            "abnormal": False,
            "领取单号": f"LYD-{box['交接箱编号']}",
            "box_id": box_id,
            "交接箱编号": box["交接箱编号"],
            "所属项目": box["所属项目"],
            "领样人": receiver,
            "登记时间": self._now(),
            "更新时间": self._now(),
        }
        self._receipts().append(header)
        return header

    def _save_line(
        self, line_values: dict[str, Any], header: dict[str, Any], receiver: str,
    ) -> None:
        piece_no = line_values["实物件号"]
        # 旧差异件被补齐记录取代：作废原差异行，保留审计痕迹
        for old in self._active_lines(int(header["box_id"])):
            if old.get("实物件号") == piece_no and old.get("领取结果") == OUTCOME_DISCREPANCY:
                old["active"] = False
                old["status"] = LINE_VOID
        line = {
            "id": store.next_id("sample_receipt_line"),
            "status": line_values["领取结果"],
            "pending": line_values["领取结果"] == OUTCOME_DISCREPANCY,
            "abnormal": line_values["领取结果"] == OUTCOME_DISCREPANCY,
            "active": True,
            "receipt_id": header["id"],
            "领样人": receiver,
            "登记时间": self._now(),
            "核销状态": WRITE_OFF_PENDING,
            "试验编号": "",
        }
        line.update(line_values)
        self._lines().append(line)

        item = self._find_item(piece_no)
        if item is not None:
            if line_values["领取结果"] == OUTCOME_CLAIMED:
                item["status"] = OUTCOME_CLAIMED
                item["pending"] = False
                item["abnormal"] = False
            else:
                item["status"] = OUTCOME_DISCREPANCY
                item["pending"] = True
                item["abnormal"] = True

        self._refresh_receipt_status(int(header["box_id"]))

    def _refresh_receipt_status(self, box_id: int) -> None:
        items = [i for i in self._items() if int(i.get("box_id", 0)) == box_id]
        active = self._active_lines(box_id)
        claimed = {ln["实物件号"] for ln in active if ln.get("领取结果") == OUTCOME_CLAIMED}
        diff = {ln["实物件号"] for ln in active if ln.get("领取结果") == OUTCOME_DISCREPANCY}
        status = self._receipt_status(box_id, len(items), claimed, diff)
        header = next(
            (r for r in self._receipts() if int(r.get("box_id", 0)) == box_id), None)
        if header is not None:
            header["status"] = status
            header["pending"] = status != RECEIPT_COMPLETE
            header["abnormal"] = bool(diff)
            header["更新时间"] = self._now()

    # ── 室内试验登记：核销实物件号 ────────────────────────────────────────────
    def register_lab_test(self, payload: dict[str, Any]) -> dict[str, Any]:
        piece_no = str(payload.get("实物件号") or "").strip()
        test_item = str(payload.get("试验项目") or "").strip()
        tester = str(payload.get("试验人") or "").strip()
        test_method = str(payload.get("试验方法") or "GB/T 50123").strip()
        test_code = str(payload.get("试验编号") or "").strip()

        if not piece_no:
            return self._fail("缺少实物件号，无法核销")
        if not test_item:
            return self._fail("缺少试验项目")
        if not tester:
            return self._fail("缺少试验人")

        with self._lock:
            line = self._claimed_line(piece_no)
            if line is None:
                return self._fail(
                    f"实物件 {piece_no} 没有生效的「已领取」记录，不能开试验单")
            if line.get("核销状态") == WRITE_OFF_DONE:
                return self._fail(
                    f"实物件 {piece_no} 已由试验单 {line.get('试验编号')} 核销，"
                    "不能重复登记试验")
            box_id = int(line["box_id"])
            open_diff = [
                ln for ln in self._active_lines(box_id)
                if ln.get("领取结果") == OUTCOME_DISCREPANCY
            ]
            if open_diff:
                pieces = "、".join(sorted(ln["实物件号"] for ln in open_diff))
                return self._fail(
                    f"交接箱 {line['交接箱编号']} 存在未解决的封条差异（{pieces}），"
                    "不能生成被核销的试验单")

            sample_code = line["样品编号"]
            new_id = store.next_id("lab_test")
            if not test_code:
                test_code = f"SY-LYD-{new_id:03d}"
            if any(t.get("试验编号") == test_code for t in store.rows("lab_test")):
                return self._fail(f"试验编号 {test_code} 已存在")

            entry = {
                "id": new_id,
                "status": "待试验",
                "pending": True,
                "abnormal": False,
                "试验编号": test_code,
                "样品编号": sample_code,
                "试验项目": test_item,
                "试验方法": test_method,
                "试验结果": "",
                "试验人": tester,
                "试验日期": self._now().split("T")[0],
                "备注说明": f"依据领取单 {self._receipt_no(box_id)} 核销实物件 {piece_no}",
            }
            store.rows("lab_test").append(entry)

            line["核销状态"] = WRITE_OFF_DONE
            line["试验编号"] = test_code
            sample = self._find_sample(sample_code)
            if sample is not None:
                sample["status"] = "检测完成"
                sample["pending"] = False

            return {
                "ok": True,
                "message": "试验登记成功，实物件已核销",
                "试验记录编号": test_code,
                "实物件号": piece_no,
                "样品编号": sample_code,
                "领取单号": self._receipt_no(box_id),
                "entry": entry,
            }

    def _receipt_no(self, box_id: int) -> str:
        header = next(
            (r for r in self._receipts() if int(r.get("box_id", 0)) == box_id), None)
        return header["领取单号"] if header else ""

    @staticmethod
    def _now() -> str:
        return datetime.now().replace(microsecond=0).isoformat()

    @staticmethod
    def _fail(message: str) -> dict[str, Any]:
        return {"ok": False, "message": message}


sample_receipt_service = SampleReceiptService()
