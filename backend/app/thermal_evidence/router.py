"""热像依据接口：会话温区、图层图表、圈选、诊断候选、标定更新、签收与审计决定。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.thermal_evidence.service import te_service

router = APIRouter(prefix="/api/thermal-evidence", tags=["热像依据与故障复查"])


class SelectionPayload(BaseModel):
    zone_ids: list[str] = Field(default_factory=list)
    circled_by: str | None = None


class EvidencePayload(BaseModel):
    session_id: str
    zone_ids: list[str] = Field(default_factory=list)
    signer: str | None = None
    note: str | None = None


class SignPayload(BaseModel):
    signer: str = ""
    statement: str | None = None
    # 视图中勾选的签收范围；缺省时使用依据生成时固化的 scope_zone_ids。
    zone_ids: list[str] | None = None


class DecisionPayload(BaseModel):
    decision: str
    reviewer: str | None = None
    reason: str | None = None


class ResetPayload(BaseModel):
    confirm: bool = False


@router.get("/sessions")
def list_sessions() -> dict[str, Any]:
    """同次巡检批次列表：每片批次的温区数、最高温与依据状态。"""
    return te_service.list_sessions()


@router.get("/sessions/{session_id}")
def session_detail(session_id: str) -> dict[str, Any]:
    """批次完整视图：当前坐标帧温区、实际输入图层图表、圈选、模型结果与最新依据。"""
    return te_service.session_detail(session_id)


@router.post("/sessions/{session_id}/selection")
def save_selection(session_id: str, payload: SelectionPayload) -> dict[str, Any]:
    """保存运维员在同一热像上的圈选温区。"""
    return te_service.save_selection(session_id, payload.zone_ids, payload.circled_by)


@router.get("/zones/{zone_id}/diagnosis")
def zone_diagnosis(zone_id: str) -> dict[str, Any]:
    """选择某个温区后查看与之相关的模型故障候选（如北区 98℃ → 轴承候选）。"""
    return te_service.zone_diagnosis(zone_id)


@router.get("/calibrations")
def list_calibrations() -> dict[str, Any]:
    return {"items": te_service.store.list("calibrations"), "total": len(te_service.store.list("calibrations"))}


@router.post("/calibrations/{calibration_id}/apply")
def apply_calibration(calibration_id: str) -> dict[str, Any]:
    """更新标定底图：切换现行坐标帧并计算温区坐标迁移（已签快照不变）。"""
    return te_service.apply_calibration(calibration_id)


@router.post("/evidence")
def create_evidence(payload: EvidencePayload) -> dict[str, Any]:
    """按所选温区生成可签收热像依据草稿；跨巡检时间/跨热像在此被拒绝。"""
    return te_service.create_evidence(
        payload.session_id, payload.zone_ids, signer=payload.signer, note=payload.note
    )


@router.post("/evidence/{evidence_id}/sign")
def sign_evidence(evidence_id: str, payload: SignPayload) -> dict[str, Any]:
    """签收依据：签收范围必须与实际影响模型的温区一致。"""
    return te_service.sign_evidence(
        evidence_id, payload.signer, payload.statement, zone_ids=payload.zone_ids
    )


@router.get("/evidence/{evidence_id}")
def get_evidence(evidence_id: str) -> dict[str, Any]:
    """依据详情 + 签收坐标帧与当前标定坐标的原部位比对。"""
    return te_service.evidence_detail(evidence_id)


@router.get("/audit-applications")
def list_audit_applications() -> dict[str, Any]:
    """诊断审计的故障复查原申请列表。"""
    return te_service.list_audit_applications()


@router.get("/audit-applications/{application_id}")
def get_audit_application(application_id: str) -> dict[str, Any]:
    """从审计打开已选温区：返回申请、签收依据、坐标核对与待启用标定。"""
    return te_service.audit_application_detail(application_id)


@router.post("/audit-applications/{application_id}/decide")
def decide_application(application_id: str, payload: DecisionPayload) -> dict[str, Any]:
    """审计处理：confirm=核对签收并通过复查；return=明确退回原申请（须给理由）。"""
    return te_service.decide_application(
        application_id, payload.decision, payload.reviewer, payload.reason
    )


@router.post("/reset")
def reset_demo() -> dict[str, Any]:
    """重置热像依据子域到初始叙事数据（测试/演示回放用）。"""
    return te_service.reset_demo()


# 兼容别名：把热像依据能力同时挂到既有 thermal 模块命名空间下，
# 例如 /api/thermal/evidence/sessions。路径段数与通用资源路由不冲突
# （通用详情的 entry_id 为 int 转换器）。
alias_router = APIRouter(prefix="/api/thermal/evidence", tags=["温度热像·依据兼容接口"])


@alias_router.get("/sessions")
def alias_list_sessions() -> dict[str, Any]:
    return te_service.list_sessions()


@alias_router.get("/sessions/{session_id}")
def alias_session_detail(session_id: str) -> dict[str, Any]:
    return te_service.session_detail(session_id)


@alias_router.post("/sessions/{session_id}/selection")
def alias_save_selection(session_id: str, payload: SelectionPayload) -> dict[str, Any]:
    return te_service.save_selection(session_id, payload.zone_ids, payload.circled_by)


@alias_router.get("/zones/{zone_id}/diagnosis")
def alias_zone_diagnosis(zone_id: str) -> dict[str, Any]:
    return te_service.zone_diagnosis(zone_id)


@alias_router.post("")
def alias_create_evidence(payload: EvidencePayload) -> dict[str, Any]:
    return te_service.create_evidence(payload.session_id, payload.zone_ids, payload.signer, payload.note)


@alias_router.post("/{evidence_id}/sign")
def alias_sign_evidence(evidence_id: str, payload: SignPayload) -> dict[str, Any]:
    return te_service.sign_evidence(
        evidence_id, payload.signer, payload.statement, zone_ids=payload.zone_ids
    )


@alias_router.get("/{evidence_id}")
def alias_get_evidence(evidence_id: str) -> dict[str, Any]:
    return te_service.evidence_detail(evidence_id)
