"""样品领取与室内试验核销的领域规则测试。

覆盖业务叙述：
- 按项目和交接箱查看样品领取单，逐件扫录封条登记实收件；
- 首件封条完好可领取，第二件封条号与送检记录冲突只能列差异件；
- 同名样品核对送检项目与钻孔，另一工程的封条不能用于本箱；
- 每件实物只生效一笔领用（含两位试验员并发提交）；
- 尚未送检的样品只能列差异件，跳级登记为已领取会被拒绝；
- 室内试验登记核销实物件号并返回试验记录编号；
- 未解决的封条差异不能生成被核销的试验单；
- 交接箱查询可从已领土样追溯到实际消耗它的试验单。
"""
from __future__ import annotations

import threading

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.seed import (
    BOX_A1, BOX_A2, BOX_B1, HW_A1_01, HW_A1_02, HW_A2_01,
    SEAL_A1_02, SEAL_A1_04, SEAL_A2_01, SEAL_B1_02,
)
from app.store import store

client = TestClient(app)

PROJ_A = "PROJ-0001"
PROJ_B = "PROJ-0002"


@pytest.fixture(autouse=True)
def reset_receipt_tables():
    """每个用例前清空领取台账，交接箱/送检记录保持种子状态。"""
    store.rows("sample_receipt").clear()
    store.rows("sample_receipt_line").clear()
    for item in store.rows("handover_item"):
        item["status"] = "待领取"
        item["pending"] = True
    for box in store.rows("handover_box"):
        box["status"] = "在途"
        box["pending"] = True
        box["abnormal"] = False
    # 恢复土样原始状态：交接箱内送检件保持「已送检」，TY-A2-01 为「待取样」
    claimable = {"TY-A1-02", "TY-A1-04", "TY-B1-02"}
    for sample in store.rows("soil_sample"):
        if sample["样品编号"] in claimable:
            sample["status"] = "已送检"
            sample["pending"] = True
        elif sample["样品编号"] == "TY-A2-01":
            sample["status"] = "待取样"
            sample["pending"] = True
    # 删除测试中可能新建的试验记录
    store.rows("lab_test")[:] = [
        row for row in store.rows("lab_test")
        if not str(row.get("试验编号", "")).startswith("SY-LYD-")
    ]
    yield


def submit(box_code: str, receiver: str, lines: list[dict]) -> dict:
    response = client.post("/api/sample-receipt/submit", json={
        "交接箱编号": box_code,
        "领样人": receiver,
        "lines": lines,
    })
    assert response.status_code == 200
    return response.json()


def box_detail(box_code: str) -> dict:
    response = client.get(f"/api/sample-receipt/boxes/{box_code}")
    assert response.status_code == 200
    return response.json()


def find_item(detail: dict, piece_no: str) -> dict:
    return next(item for item in detail["items"] if item["实物件号"] == piece_no)


class TestHandoverBoxQuery:
    def test_list_boxes_by_project(self):
        response = client.get(f"/api/sample-receipt/boxes?project_id={PROJ_A}")
        data = response.json()
        codes = [item["交接箱编号"] for item in data["items"]]
        assert BOX_A1 in codes and BOX_A2 in codes
        assert BOX_B1 not in codes  # 属于 PROJ-0002
        assert all(item["已领取件数"] == 0 for item in data["items"])

    def test_keyword_search_box(self):
        response = client.get(f"/api/sample-receipt/boxes?keyword={BOX_A1}")
        data = response.json()
        assert [item["交接箱编号"] for item in data["items"]] == [BOX_A1]
        assert data["items"][0]["实物件总数"] == 2


class TestSealVerification:
    def test_intact_first_piece_claimed(self):
        """首件封条完好：封条一致且样品已送检，可直接登记已领取。"""
        result = submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_01, "扫录封条号": SEAL_A1_02, "领取结果": "已领取"},
        ])
        assert result["ok"] is True
        assert result["entry"]["领取单状态"] == "待核对"  # 第二件尚未处理
        detail = box_detail(BOX_A1)
        first = find_item(detail, HW_A1_01)
        assert first["领取结果"] == "已领取"
        assert first["封条核对结果"] == "一致"
        assert first["核销状态"] == "未核销"

    def test_conflicting_seal_must_be_discrepancy(self):
        """第二件扫到别的封条：与送检记录冲突，跳级登记已领取被拒绝。"""
        result = submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_02, "扫录封条号": "FT-WRONG-99", "领取结果": "已领取"},
        ])
        assert result["ok"] is False
        assert "封条" in result["message"] and "差异件" in result["message"]
        # 没有写入任何生效记录
        detail = box_detail(BOX_A1)
        second = find_item(detail, HW_A1_02)
        assert second["领取结果"] == ""

    def test_conflicting_seal_can_be_logged_as_discrepancy(self):
        """同一冲突封条允许列为差异件，领取单进入差异待处理。"""
        result = submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_02, "扫录封条号": "FT-WRONG-99",
             "领取结果": "差异件", "差异说明": "封条号与送检记录不符"},
        ])
        assert result["ok"] is True
        assert result["entry"]["领取单状态"] == "差异待处理"
        assert HW_A1_02 in result["entry"]["unresolved_discrepancies"]
        detail = box_detail(BOX_A1)
        second = find_item(detail, HW_A1_02)
        assert second["领取结果"] == "差异件"
        assert second["封条核对结果"] == "不一致"

    def test_other_project_seal_rejected_even_as_discrepancy(self):
        """另一工程（PROJ-B）的封条不能用于本箱，列差异件也被拒绝。"""
        result = submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_02, "扫录封条号": SEAL_B1_02, "领取结果": "差异件"},
        ])
        assert result["ok"] is False
        assert "另一工程" in result["message"]

    def test_seal_from_other_box_same_project_still_conflicts(self):
        """本项目其他箱的封条用在本箱实物上：非跨工程，按封条不一致处理。"""
        result = submit(BOX_A2, "周试验员", [
            {"实物件号": HW_A2_01, "扫录封条号": SEAL_A1_02, "领取结果": "差异件"},
        ])
        assert result["ok"] is True
        detail = box_detail(BOX_A2)
        item = find_item(detail, HW_A2_01)
        assert item["领取结果"] == "差异件" and item["封条核对结果"] == "不一致"

    def test_wrong_sample_code_rejected(self):
        """同名样品核对：扫录的样品编号与送检记录不一致直接拒绝。"""
        result = submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_01, "扫录封条号": SEAL_A1_02,
             "样品编号": "TY-B1-01", "领取结果": "已领取"},
        ])
        assert result["ok"] is False
        assert "送检项目和钻孔" in result["message"]


class TestNotYetSubmittedSample:
    def test_unsubmitted_sample_cannot_be_claimed(self):
        """尚未送检（待取样）的样品跳级登记为已领取，拒绝。"""
        result = submit(BOX_A2, "周试验员", [
            {"实物件号": HW_A2_01, "扫录封条号": SEAL_A2_01, "领取结果": "已领取"},
        ])
        assert result["ok"] is False
        assert "尚未送检" in result["message"]

    def test_unsubmitted_sample_can_be_discrepancy(self):
        """尚未送检的样品可以列为差异件。"""
        result = submit(BOX_A2, "周试验员", [
            {"实物件号": HW_A2_01, "扫录封条号": SEAL_A2_01, "领取结果": "差异件"},
        ])
        assert result["ok"] is True
        detail = box_detail(BOX_A2)
        assert find_item(detail, HW_A2_01)["领取结果"] == "差异件"


class TestSingleEffectiveClaim:
    def _claim(self, receiver: str, outcomes: dict) -> dict:
        return submit(BOX_A1, receiver, [
            {"实物件号": piece, "扫录封条号": seal, "领取结果": outcome}
            for piece, (seal, outcome) in outcomes.items()
        ])

    def test_second_claim_of_same_piece_rejected(self):
        self._claim("周试验员", {HW_A1_01: (SEAL_A1_02, "已领取")})
        result = self._claim("吴试验员", {HW_A1_01: (SEAL_A1_02, "已领取")})
        assert result["ok"] is False
        assert "只生效一笔领用" in result["message"]

    def test_concurrent_submissions_only_one_effective_claim(self):
        """两位试验员同时提交同一件实物的领取，只允许一笔生效。"""
        results: list[dict] = []
        barrier = threading.Barrier(2)

        def worker(receiver: str) -> None:
            barrier.wait()
            results.append(submit(BOX_A1, receiver, [
                {"实物件号": HW_A1_02, "扫录封条号": SEAL_A1_04, "领取结果": "已领取"},
            ]))

        threads = [threading.Thread(target=worker, args=(name,))
                   for name in ("周试验员", "吴试验员")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        oks = [r["ok"] for r in results]
        assert oks.count(True) == 1 and oks.count(False) == 1
        failed = next(r for r in results if not r["ok"])
        assert "只生效一笔领用" in failed["message"]
        detail = box_detail(BOX_A1)
        active_claims = [
            item for item in detail["items"]
            if item["实物件号"] == HW_A1_02 and item["领取结果"] == "已领取"
        ]
        assert len(active_claims) == 1


class TestDiscrepancyResolution:
    def test_resolve_discrepancy_then_box_complete(self):
        """补齐正确封条后：旧差异记录作废，新领取生效，整箱领齐。"""
        submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_02, "扫录封条号": "FT-WRONG-99", "领取结果": "差异件"},
        ])
        # 旧差异行作废、新领取生效
        result = submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_02, "扫录封条号": SEAL_A1_04, "领取结果": "已领取"},
        ])
        assert result["ok"] is True
        all_lines = store.rows("sample_receipt_line")
        piece_lines = [ln for ln in all_lines if ln["实物件号"] == HW_A1_02]
        assert [ln["领取结果"] for ln in piece_lines] == ["差异件", "已领取"]
        assert [ln["status"] for ln in piece_lines] == ["已作废", "已领取"]
        assert [ln["active"] for ln in piece_lines] == [False, True]
        # 首件也领取后整箱领齐
        submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_01, "扫录封条号": SEAL_A1_02, "领取结果": "已领取"},
        ])
        detail = box_detail(BOX_A1)
        assert detail["box"]["领取单状态"] == "已领齐"
        assert detail["unresolved_discrepancies"] == []


class TestLabTestRegistration:
    def _claim_box_a1(self) -> None:
        submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_01, "扫录封条号": SEAL_A1_02, "领取结果": "已领取"},
            {"实物件号": HW_A1_02, "扫录封条号": SEAL_A1_04, "领取结果": "已领取"},
        ])

    def register(self, piece_no: str, tester: str = "接班试验员") -> dict:
        response = client.post("/api/sample-receipt/lab-test/register", json={
            "实物件号": piece_no,
            "试验项目": "常规物理力学试验",
            "试验人": tester,
        })
        assert response.status_code == 200
        return response.json()

    def test_register_writes_off_piece_and_returns_test_code(self):
        self._claim_box_a1()
        result = self.register(HW_A1_01)
        assert result["ok"] is True
        test_code = result["entry"]["试验记录编号"]
        assert test_code.startswith("SY-LYD-")
        # 回执读回：实物件已核销并挂上试验编号
        detail = box_detail(BOX_A1)
        first = find_item(detail, HW_A1_01)
        assert first["核销状态"] == "已核销"
        assert first["试验编号"] == test_code
        consumed = {row["实物件号"]: row["试验编号"]
                    for row in detail["consumed_lab_tests"]}
        assert consumed.get(HW_A1_01) == test_code
        # 土样被试验消耗后状态推进
        sample = next(s for s in store.rows("soil_sample") if s["样品编号"] == "TY-A1-02")
        assert sample["status"] == "检测完成"

    def test_duplicate_register_of_same_piece_rejected(self):
        self._claim_box_a1()
        first = self.register(HW_A1_01)
        assert first["ok"] is True
        second = self.register(HW_A1_01)
        assert second["ok"] is False
        assert "重复登记" in second["message"]

    def test_unclaimed_piece_cannot_register(self):
        # 未做任何领取直接登记试验
        result = self.register(HW_A1_01)
        assert result["ok"] is False
        assert "已领取" in result["message"]

    def test_open_seal_discrepancy_blocks_write_off(self):
        """未解决的封条差异不能生成一张被核销的试验单（哪怕是完好件）。"""
        submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_01, "扫录封条号": SEAL_A1_02, "领取结果": "已领取"},
            {"实物件号": HW_A1_02, "扫录封条号": "FT-WRONG-99", "领取结果": "差异件"},
        ])
        result = self.register(HW_A1_01)
        assert result["ok"] is False
        assert "封条差异" in result["message"]
        # 完好件仍处于未核销，没有产生试验单
        detail = box_detail(BOX_A1)
        assert find_item(detail, HW_A1_01)["核销状态"] == "未核销"
        assert detail["consumed_lab_tests"] == []

    def test_after_resolving_discrepancy_registration_allowed(self):
        """差异补齐后，完好件与补齐件都能继续登记试验。"""
        submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_01, "扫录封条号": SEAL_A1_02, "领取结果": "已领取"},
            {"实物件号": HW_A1_02, "扫录封条号": "FT-WRONG-99", "领取结果": "差异件"},
        ])
        blocked = self.register(HW_A1_01)
        assert blocked["ok"] is False
        # 补齐第二件
        submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_02, "扫录封条号": SEAL_A1_04, "领取结果": "已领取"},
        ])
        first_test = self.register(HW_A1_01)
        second_test = self.register(HW_A1_02)
        assert first_test["ok"] is True and second_test["ok"] is True
        detail = box_detail(BOX_A1)
        assert len(detail["consumed_lab_tests"]) == 2
        assert detail["box"]["已核销件数"] == 2


class TestEndToEndABoxScenario:
    """完整走查业务叙述里的 A 箱接班场景。"""

    def test_full_handoff_flow(self):
        # 1. 扫录 A 箱两件，第二件填另一封条 → 首件已领取、第二件差异
        scan = submit(BOX_A1, "周试验员", [
            {"实物件号": HW_A1_01, "扫录封条号": SEAL_A1_02, "领取结果": "已领取"},
            {"实物件号": HW_A1_02, "扫录封条号": "FT-WRONG-99",
             "领取结果": "差异件", "差异说明": "封条冲突待查"},
        ])
        assert scan["ok"] is True
        assert scan["entry"]["领取单状态"] == "差异待处理"

        # 2. 接班试验员拿第一件登记试验 → 因第二件差异未解决被拒绝
        blocked = client.post("/api/sample-receipt/lab-test/register", json={
            "实物件号": HW_A1_01,
            "试验项目": "常规物理力学试验",
            "试验人": "接班试验员",
        }).json()
        assert blocked["ok"] is False

        # 3. 补齐第二件正确封条
        fixed = submit(BOX_A1, "接班试验员", [
            {"实物件号": HW_A1_02, "扫录封条号": SEAL_A1_04, "领取结果": "已领取"},
        ])
        assert fixed["ok"] is True
        assert fixed["entry"]["领取单状态"] == "已领齐"

        # 4. 再拿第一件登记试验并读回回执
        registered = client.post("/api/sample-receipt/lab-test/register", json={
            "实物件号": HW_A1_01,
            "试验项目": "常规物理力学试验",
            "试验人": "接班试验员",
        }).json()
        assert registered["ok"] is True
        test_code = registered["entry"]["试验记录编号"]

        detail = box_detail(BOX_A1)
        first = find_item(detail, HW_A1_01)
        second = find_item(detail, HW_A1_02)
        # 第一件只被核销一次、不重复登记
        assert first["核销状态"] == "已核销" and first["试验编号"] == test_code
        assert second["核销状态"] == "未核销" and second["试验编号"] == ""
        # 5. 第一件重复登记被拒绝
        again = client.post("/api/sample-receipt/lab-test/register", json={
            "实物件号": HW_A1_01,
            "试验项目": "固结试验",
            "试验人": "接班试验员",
        }).json()
        assert again["ok"] is False
        # 6. 回到交接箱查询，能从已领土样找到消耗它的试验单
        assert any(row["实物件号"] == HW_A1_01 and row["试验编号"] == test_code
                   for row in detail["consumed_lab_tests"])
