"""热像依据验收叙事测试：同次巡检、跨时间禁并、签收范围一致、坐标迁移与审计决定。

每个用例使用独立临时 SQLite，不依赖运行中的服务；HTTP 行为已通过
uvicorn + curl 按同一叙事手工核验。
"""
from __future__ import annotations

import os
from pathlib import Path

# 避免导入子域单例时在仓库内创建 runtime 数据库；用例本身一律注入独立 store。
os.environ.setdefault("THERMAL_EVIDENCE_DB", "/tmp/te-pytest-default.sqlite3")

import pytest

from app.thermal_evidence.service import BusinessError, ThermalEvidenceService
from app.thermal_evidence.store import ThermalEvidenceStore


@pytest.fixture()
def svc(tmp_path: Path) -> ThermalEvidenceService:
    store = ThermalEvidenceStore(tmp_path / "thermal-evidence.sqlite3")
    return ThermalEvidenceService(store)


def test_seed_contains_canonical_scenario(svc: ThermalEvidenceService):
    detail = svc.session_detail("INS-20261207-AM")
    north = next(z for z in detail["zones"] if z["id"] == "Z-NORTH")
    assert north["short_name"] == "北区"
    assert north["max_temp"] == 98.0
    assert north["rise"] == 32.0

    assert detail["selection"]["zone_ids"] == ["Z-NORTH", "Z-EAST"]
    assert {layer["id"] for layer in detail["layers"]} == {
        "L-THERM-GRID", "L-ANOMALY", "L-ZONE-STATS"
    }
    model = detail["model_run"]
    assert model["input_zone_ids"] == ["Z-NORTH", "Z-EAST"]
    assert any(c["fault_type"] == "轴承故障" and c["related_zone_id"] == "Z-NORTH"
               for c in model["candidates"])

    evidence = detail["evidence"]
    assert evidence["status"] == "已签收"
    assert evidence["scope_zone_ids"] == model["input_zone_ids"]
    assert evidence["coordinate_frame_id"] == "CAL-20261120-V1"
    assert evidence["signature"]["scope_matches_model"] is True

    app = svc.get_application("AUD-APP-20261207-01")
    assert app["status"] == "待复查"
    assert app["evidence_id"] == "TEV-20261207-01"
    v2 = svc.get_calibration("CAL-20261207-V2")
    assert v2["status"] == "待启用"
    assert "重新标定" in v2["map_name"]


def test_selecting_north_98_shows_bearing_candidates(svc: ThermalEvidenceService):
    diagnosis = svc.zone_diagnosis("Z-NORTH")
    assert diagnosis["zone"]["max_temp"] == 98.0
    faults = [c["fault_type"] for c in diagnosis["candidates"]]
    assert faults and all(f == "轴承故障" for f in faults)
    top = diagnosis["candidates"][0]
    assert top["rise"] == 32.0 and top["score"] >= 0.8
    assert "98.0" in top["reason"] and "轴承" in top["reason"]


def test_zones_from_different_inspection_times_cannot_merge(svc: ThermalEvidenceService):
    with pytest.raises(BusinessError) as exc:
        svc.create_evidence(
            "INS-20261207-AM", ["Z-NORTH", "Z-WEST-OLD"], signer="周岭"
        )
    assert exc.value.code == "CROSS_INSPECTION_TIME"
    assert "不同巡检时间" in exc.value.message
    assert "2026-12-06" in exc.value.message

    # 直接用昨日批次做会话，混入今日北区同样被拒。
    with pytest.raises(BusinessError) as exc2:
        svc.create_evidence(
            "INS-20261206-PM", ["Z-WEST-OLD", "Z-NORTH"], signer="周岭"
        )
    assert exc2.value.code in {"CROSS_INSPECTION_TIME", "CROSS_SESSION"}


def test_same_inspection_two_zones_builds_evidence_snapshot(svc: ThermalEvidenceService):
    result = svc.create_evidence(
        "INS-20261207-AM", ["Z-NORTH", "Z-EAST"], signer="周岭"
    )
    assert result["ok"] is True
    ev = result["evidence"]
    assert ev["status"] == "草稿"
    assert [z["id"] for z in ev["zones_snapshot"]] == ["Z-NORTH", "Z-EAST"]
    assert len(ev["layers_snapshot"]) == 3
    assert ev["coordinate_frame_id"] == "CAL-20261120-V1"
    north_snap = next(z for z in ev["zones_snapshot"] if z["id"] == "Z-NORTH")
    assert north_snap["geometry"]["center"] == [195, 130]


def test_sign_scope_must_equal_model_influenced_zones(svc: ThermalEvidenceService):
    draft = svc.create_evidence(
        "INS-20261207-AM", ["Z-NORTH"], signer="周岭"
    )["evidence"]
    with pytest.raises(BusinessError) as exc:
        svc.sign_evidence(draft["id"], "周岭")
    assert exc.value.code == "SCOPE_MISMATCH"
    assert set(exc.value.extra["model_zone_ids"]) == {"Z-NORTH", "Z-EAST"}
    assert exc.value.extra["scope_zone_ids"] == ["Z-NORTH"]

    good = svc.create_evidence(
        "INS-20261207-AM", ["Z-EAST", "Z-NORTH"], signer="周岭"
    )["evidence"]
    signed = svc.sign_evidence(good["id"], "周岭")["evidence"]
    assert signed["status"] == "已签收"
    assert signed["signature"]["scope_matches_model"] is True
    assert signed["signature"]["signer"] == "周岭"
    # 重复签收幂等返回
    again = svc.sign_evidence(good["id"], "周岭")
    assert again["ok"] is True


def test_sign_uses_view_checkbox_scope_and_rejects_override_mismatch(svc: ThermalEvidenceService):
    draft = svc.create_evidence(
        "INS-20261207-AM", ["Z-NORTH", "Z-EAST"], signer="周岭"
    )["evidence"]
    # 视图里取消勾选东区后直接签收：提交范围只有北区，服务端按提交范围校验。
    with pytest.raises(BusinessError) as exc:
        svc.sign_evidence(draft["id"], "周岭", zone_ids=["Z-NORTH"])
    assert exc.value.code == "SCOPE_MISMATCH"
    # 校验失败不落盘，依据仍是草稿且原范围未被改写。
    reloaded = svc.get_evidence(draft["id"])
    assert reloaded["status"] == "草稿"
    assert reloaded["scope_zone_ids"] == ["Z-NORTH", "Z-EAST"]
    # 勾选回模型范围后签收成功。
    signed = svc.sign_evidence(draft["id"], "周岭", zone_ids=["Z-NORTH", "Z-EAST"])["evidence"]
    assert signed["status"] == "已签收"
    assert signed["signature"]["scope_zone_ids"] == ["Z-NORTH", "Z-EAST"]


def test_selection_validation_keeps_same_image(svc: ThermalEvidenceService):
    ok = svc.save_selection("INS-20261207-AM", ["Z-NORTH", "Z-EAST"])
    assert ok["selection"]["zone_ids"] == ["Z-NORTH", "Z-EAST"]
    with pytest.raises(BusinessError) as exc:
        svc.save_selection("INS-20261207-AM", ["Z-NORTH", "Z-WEST-OLD"])
    assert exc.value.code in {"ZONE_SESSION_MISMATCH", "CROSS_INSPECTION_TIME"}
    with pytest.raises(BusinessError):
        svc.save_selection("INS-20261207-AM", [])


def test_recalibration_moves_coordinates_but_signed_conclusion_keeps_original_location(
    svc: ThermalEvidenceService,
):
    seeded = svc.get_evidence("TEV-20261207-01")
    before = svc.coordinate_check(seeded)
    north_before = next(r for r in before["rows"] if r["zone_id"] == "Z-NORTH")
    assert north_before["coordinate_changed"] is False
    assert north_before["signed_center"] == [195, 130]

    applied = svc.apply_calibration("CAL-20261207-V2")
    move = next(m for m in applied["coordinate_moves"] if m["zone_id"] == "Z-NORTH")
    assert move["from_center"] == [195.0, 130.0]
    assert move["to_center"] == [215.0, 114.0]

    # 已签快照不被标定更新改写。
    reloaded = svc.get_evidence("TEV-20261207-01")
    north_snap = next(z for z in reloaded["zones_snapshot"] if z["id"] == "Z-NORTH")
    assert north_snap["geometry"]["center"] == [195, 130]
    assert reloaded["coordinate_frame_id"] == "CAL-20261120-V1"

    check = svc.coordinate_check(reloaded)
    north_after = next(r for r in check["rows"] if r["zone_id"] == "Z-NORTH")
    assert north_after["signed_center"] == [195, 130]
    assert north_after["current_center"] == [215.0, 114.0]
    assert north_after["coordinate_changed"] is True
    assert north_after["identity_matched"] is True
    assert "原部位" in north_after["review_basis"]

    detail = svc.audit_application_detail("AUD-APP-20261207-01")
    assert detail["pending_calibration"] is None
    assert detail["active_calibration"]["id"] == "CAL-20261207-V2"


def test_audit_confirm_verifies_signed_north(svc: ThermalEvidenceService):
    result = svc.decide_application(
        "AUD-APP-20261207-01", "confirm", "林审（诊断审计）", None
    )
    assert result["ok"] is True
    detail = result["detail"]
    assert detail["application"]["status"] == "已核对通过"
    assert detail["application"]["decision"] == "confirm"
    assert detail["evidence"]["status"] == "审计已核对"
    assert "北区" in result["message"] and "98.0" in result["message"]

    with pytest.raises(BusinessError) as exc:
        svc.decide_application("AUD-APP-20261207-01", "confirm", "林审", None)
    assert exc.value.code == "ALREADY_DECIDED"


def test_audit_return_requires_reason_and_records_rejection(svc: ThermalEvidenceService):
    with pytest.raises(BusinessError) as exc:
        svc.decide_application(
            "AUD-APP-20261207-01", "return", "林审", "太短"
        )
    assert exc.value.code == "RETURN_REASON_REQUIRED"

    reason = "重新标定后北区坐标与签收底图不一致，且缺少轴承复测振动数据，原申请退回补充。"
    result = svc.decide_application(
        "AUD-APP-20261207-01", "return", "林审（诊断审计）", reason
    )
    assert result["ok"] is True
    app = result["detail"]["application"]
    ev = result["detail"]["evidence"]
    assert app["status"] == "已退回"
    assert app["decision"] == "return"
    assert app["return_reason"] == reason
    assert ev["status"] == "已退回"
    assert any(e["type"] == "return" for e in app["events"])

    with pytest.raises(BusinessError) as exc2:
        svc.decide_application("AUD-APP-20261207-01", "confirm", "林审", None)
    assert exc2.value.code == "ALREADY_DECIDED"


def test_reset_restores_initial_narrative(svc: ThermalEvidenceService):
    svc.decide_application("AUD-APP-20261207-01", "return", "林审", "测试退回理由足够长")
    assert svc.get_application("AUD-APP-20261207-01")["status"] == "已退回"
    svc.reset_demo()
    assert svc.get_application("AUD-APP-20261207-01")["status"] == "待复查"
    assert svc.get_evidence("TEV-20261207-01")["status"] == "已签收"
    assert svc.get_calibration("CAL-20261207-V2")["status"] == "待启用"
