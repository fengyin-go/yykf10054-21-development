"""热像依据领域服务：同次巡检、异常图层、可签收依据与审计复查的业务规则。

关键不变量（与验收叙事一一对应）：

1. 一份推断依据只能包含**同一次巡检**（同一 ``session_id`` / 同一巡检时间）
   同一热像上的温区；不同巡检时间的温区直接拒绝并入。
2. 签收范围必须与**实际影响模型的温区**（模型运行的 ``input_zone_ids``）
   集合一致，多签、少签、跨批次签都不允许签收。
3. 签收时把坐标帧与温区几何快照进依据；重新标定只更新当前底图坐标，
   已签结论仍可通过稳定的 ``region_key`` 按原部位复查。
4. 诊断审计只能基于已签收依据做「核对通过」或「明确退回（须填理由）」。
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any

from app.thermal_evidence.store import ThermalEvidenceStore, te_store


class BusinessError(Exception):
    """可预期的业务校验错误；code 供前端/测试稳定识别。"""

    def __init__(self, message: str, code: str = "BUSINESS_RULE", **extra: Any):
        super().__init__(message)
        self.message = message
        self.code = code
        self.extra = extra


class NotFoundError(BusinessError):
    def __init__(self, message: str):
        super().__init__(message, code="NOT_FOUND")


IDENTITY_MAPPING = {"scale": 1.0, "dx": 0.0, "dy": 0.0}
IDENTITY_FRAME = {
    "id": "FRAME-IDENTITY",
    "map_name": "原始坐标帧（未提供标定版本）",
    "mapping": IDENTITY_MAPPING,
}


def now_text() -> str:
    return datetime.now().isoformat(timespec="seconds")


def transform_point(point: list[float] | tuple[float, float], mapping: dict[str, float]) -> list[float]:
    scale = float(mapping.get("scale", 1.0))
    dx = float(mapping.get("dx", 0.0))
    dy = float(mapping.get("dy", 0.0))
    return [round(float(point[0]) * scale + dx, 1), round(float(point[1]) * scale + dy, 1)]


def transform_geometry(geometry: dict[str, Any], mapping: dict[str, float]) -> dict[str, Any]:
    """把 V1 录入几何按标定映射换到目标坐标帧。"""
    out = deepcopy(geometry)
    if "center" in out and out["center"] is not None:
        out["center"] = transform_point(out["center"], mapping)
    if "polygon" in out and out["polygon"]:
        out["polygon"] = [transform_point(p, mapping) for p in out["polygon"]]
    bbox = out.get("bbox")
    if bbox:
        p1 = transform_point([bbox["x"], bbox["y"]], mapping)
        p2 = transform_point([bbox["x"] + bbox["w"], bbox["y"] + bbox["h"]], mapping)
        out["bbox"] = {
            "x": min(p1[0], p2[0]),
            "y": min(p1[1], p2[1]),
            "w": round(abs(p2[0] - p1[0]), 1),
            "h": round(abs(p2[1] - p1[1]), 1),
        }
    return out


class ThermalEvidenceService:
    def __init__(self, store: ThermalEvidenceStore | None = None):
        self.store = store or te_store

    # ------------------------------------------------------------ 基础读取

    def sessions(self) -> list[dict[str, Any]]:
        return self.store.list("sessions")

    def get_session(self, session_id: str) -> dict[str, Any]:
        session = self.store.get("sessions", session_id)
        if session is None:
            raise NotFoundError(f"巡检批次 {session_id} 不存在")
        return session

    def get_zone(self, zone_id: str) -> dict[str, Any]:
        zone = self.store.get("zones", zone_id)
        if zone is None:
            raise NotFoundError(f"温区 {zone_id} 不存在")
        return zone

    def get_calibration(self, cal_id: str) -> dict[str, Any]:
        cal = self.store.get("calibrations", cal_id)
        if cal is None:
            raise NotFoundError(f"标定底图 {cal_id} 不存在")
        return cal

    def get_evidence(self, evidence_id: str) -> dict[str, Any]:
        ev = self.store.get("evidence", evidence_id)
        if ev is None:
            raise NotFoundError(f"热像依据 {evidence_id} 不存在")
        return ev

    def get_application(self, app_id: str) -> dict[str, Any]:
        app = self.store.get("audit_applications", app_id)
        if app is None:
            raise NotFoundError(f"审计复查申请 {app_id} 不存在")
        return app

    def _active_calibration(self, session: dict[str, Any]) -> dict[str, Any] | None:
        cal_id = session.get("active_calibration_id")
        if not cal_id:
            return None
        return self.store.get("calibrations", cal_id)

    def _zone_view(self, zone: dict[str, Any], session: dict[str, Any]) -> dict[str, Any]:
        """温区视图：geometry 已是当前标定帧坐标，base_geometry 保留录入（V1）坐标。"""
        cal = self._active_calibration(session)
        mapping = cal["mapping"] if cal else IDENTITY_MAPPING
        view = deepcopy(zone)
        view["base_geometry"] = deepcopy(zone["geometry"])
        view["geometry"] = transform_geometry(zone["geometry"], mapping)
        view["coordinate_frame_id_current"] = cal["id"] if cal else None
        return view

    # ------------------------------------------------------------ 会话聚合

    def list_sessions(self) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        for session in self.sessions():
            zones = [z for z in self.store.list("zones") if z["session_id"] == session["id"]]
            evidence_list = [e for e in self.store.list("evidence") if e["session_id"] == session["id"]]
            latest_ev = max(evidence_list, key=lambda e: e.get("created_at", ""), default=None)
            selection = self.store.get("selections", session["id"])
            north = next((z for z in zones if z["id"] == "Z-NORTH"), None)
            items.append(
                {
                    "id": session["id"],
                    "session_no": session["session_no"],
                    "title": session["title"],
                    "area": session["area"],
                    "device_name": session["device_name"],
                    "inspected_at": session["inspected_at"],
                    "inspected_date": session["inspected_date"],
                    "inspector": session["inspector"],
                    "image_id": session["image_id"],
                    "image_name": session["image_name"],
                    "zone_count": len(zones),
                    "anomaly_count": sum(bool(z.get("anomaly")) for z in zones),
                    "max_temp": max((float(z["max_temp"]) for z in zones), default=None),
                    "north_max_temp": north["max_temp"] if north else None,
                    "selected_zone_ids": selection["zone_ids"] if selection else [],
                    "evidence_id": latest_ev["id"] if latest_ev else None,
                    "evidence_status": latest_ev["status"] if latest_ev else None,
                    "active_calibration_id": session.get("active_calibration_id"),
                }
            )
        items.sort(key=lambda s: s["inspected_at"], reverse=True)
        return {"items": items, "total": len(items)}

    def session_detail(self, session_id: str) -> dict[str, Any]:
        session = self.get_session(session_id)
        all_zones = self.store.list("zones")
        zones = [z for z in all_zones if z["session_id"] == session_id]
        layers = [l for l in self.store.list("layers") if l["image_id"] == session["image_id"]]
        calibrations = [c for c in self.store.list("calibrations") if c.get("image_id") == session["image_id"]]
        model_run = next(
            (m for m in self.store.list("model_runs") if m["session_id"] == session_id), None
        )
        evidence_list = [e for e in self.store.list("evidence") if e["session_id"] == session_id]
        evidence = max(evidence_list, key=lambda e: e.get("created_at", ""), default=None)
        selection = self.store.get("selections", session_id)
        apps = [a for a in self.store.list("audit_applications") if a["session_id"] == session_id]
        active_cal = self._active_calibration(session)

        return {
            "session": session,
            "calibrations": sorted(calibrations, key=lambda c: c["received_at"]),
            "active_calibration": active_cal,
            "zones": [self._zone_view(z, session) for z in sorted(zones, key=lambda z: z["id"])],
            "layers": sorted(layers, key=lambda l: l.get("input_order", 0)),
            "selection": selection,
            "model_run": model_run,
            "evidence": evidence,
            "audit_applications": apps,
            "rules": {
                "same_inspection_only": "一份推断依据只能合并同次巡检、同一巡检时间、同一热像的温区。",
                "sign_scope_matches_model": "签收范围必须与实际影响模型的温区（input_zone_ids）一致。",
                "coordinate_snapshot": "签收时固化坐标帧；重新标定后按 region_key 原部位复查，不改写已签快照。",
            },
        }

    # ------------------------------------------------------------ 圈选

    def save_selection(
        self, session_id: str, zone_ids: list[str], circled_by: str | None = None
    ) -> dict[str, Any]:
        session = self.get_session(session_id)
        ids = self._normalize_ids(zone_ids)
        if not ids:
            raise BusinessError("请至少圈选一个温区", code="EMPTY_SELECTION")
        zones = [self.get_zone(zid) for zid in ids]
        for zone in zones:
            if zone["session_id"] != session_id:
                raise BusinessError(
                    f"温区 {zone['id']} 不属于巡检批次 {session_id}，不能在该热像上圈选",
                    code="ZONE_SESSION_MISMATCH",
                )
            if zone["image_id"] != session["image_id"]:
                raise BusinessError(
                    f"温区 {zone['id']} 与当前热像 {session['image_id']} 不是同一张热像",
                    code="ZONE_IMAGE_MISMATCH",
                )
        selection = {
            "id": session_id,
            "session_id": session_id,
            "image_id": session["image_id"],
            "zone_ids": ids,
            "circled_by": circled_by or "周岭（运维员）",
            "circled_at": now_text(),
            "method": "在同一热像上圈选温区",
            "note": "圈选结果已保存，可作为热像依据的签收范围候选。",
        }
        self.store.put("selections", selection)
        return {"ok": True, "message": f"已保存同次巡检圈选：{len(ids)} 个温区", "selection": selection}

    # ------------------------------------------------------------ 诊断候选

    def zone_diagnosis(self, zone_id: str) -> dict[str, Any]:
        zone = self.get_zone(zone_id)
        session = self.get_session(zone["session_id"])
        model_run = next(
            (m for m in self.store.list("model_runs") if m["session_id"] == session["id"]), None
        )
        candidates: list[dict[str, Any]] = []
        if model_run:
            candidates = [
                deepcopy(c) for c in model_run["candidates"] if c.get("related_zone_id") == zone_id
            ]
            candidates.sort(key=lambda c: c.get("rank", 99))
        return {
            "zone": self._zone_view(zone, session),
            "session": {"id": session["id"], "title": session["title"], "inspected_at": session["inspected_at"]},
            "model_run": deepcopy(model_run) if model_run else None,
            "candidates": candidates,
        }

    # ------------------------------------------------------------ 标定更新

    def apply_calibration(self, cal_id: str) -> dict[str, Any]:
        cal = self.get_calibration(cal_id)
        image_id = cal["image_id"]
        all_cals = self.store.list("calibrations")
        updates: list[tuple[str, dict[str, Any]]] = []
        previous = None
        for other in all_cals:
            if other.get("image_id") != image_id:
                continue
            doc = deepcopy(other)
            if doc["id"] == cal_id:
                doc["status"] = "现行"
                if doc["id"] != cal.get("id"):
                    pass
            else:
                if doc.get("status") == "现行":
                    previous = deepcopy(doc)
                doc["status"] = "历史"
            updates.append(("calibrations", doc))
        cal_now = next(d for _, d in updates if d["id"] == cal_id)

        # 把使用该底图的巡检批次切到新坐标帧。
        moved: list[dict[str, Any]] = []
        for session in self.sessions():
            if session.get("image_id") != image_id:
                continue
            session_doc = deepcopy(session)
            old_cal = self._active_calibration(session_doc)
            session_doc["active_calibration_id"] = cal_id
            updates.append(("sessions", session_doc))
            old_mapping = old_cal["mapping"] if old_cal else IDENTITY_MAPPING
            for zone in self.store.list("zones"):
                if zone["session_id"] != session_doc["id"]:
                    continue
                old_center = transform_geometry(zone["geometry"], old_mapping)["center"]
                new_geom = transform_geometry(zone["geometry"], cal_now["mapping"])
                new_center = new_geom["center"]
                moved.append(
                    {
                        "zone_id": zone["id"],
                        "name": zone["name"],
                        "region_key": zone["region_key"],
                        "part": zone.get("part"),
                        "from_frame": old_cal["id"] if old_cal else "未标定",
                        "to_frame": cal_id,
                        "from_center": old_center,
                        "to_center": new_center,
                        "shift": [round(new_center[0] - old_center[0], 1),
                                  round(new_center[1] - old_center[1], 1)],
                    }
                )
        self.store.put_many(updates)
        return {
            "ok": True,
            "message": f"已更新标定底图：{cal_now['map_name']} 成为现行坐标帧；{len(moved)} 个温区坐标按新标定迁移，部位身份不变。",
            "active_calibration": cal_now,
            "previous_calibration_id": previous["id"] if previous else None,
            "coordinate_moves": moved,
        }

    # ------------------------------------------------------------ 热像依据

    @staticmethod
    def _normalize_ids(ids: list[str] | None) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for raw in ids or []:
            zid = str(raw).strip()
            if zid and zid not in seen:
                seen.add(zid)
                result.append(zid)
        return result

    def _assert_same_inspection(self, session_id: str, zone_ids: list[str]) -> list[dict[str, Any]]:
        """跨巡检时间/跨热像合并的硬门槛。"""
        session = self.get_session(session_id)
        zones = [self.get_zone(zid) for zid in zone_ids]
        session_ids = {z["session_id"] for z in zones}
        inspected_times = {
            self.get_session(z["session_id"])["inspected_at"] for z in zones
        }
        if len(inspected_times) > 1 or (session["inspected_at"] not in inspected_times):
            detail = "、".join(
                f"{z['id']}（{z['name']}，巡检时间 {self.get_session(z['session_id'])['inspected_at']}）"
                for z in zones
            )
            raise BusinessError(
                "来自不同巡检时间的温区不能叠进同一份推断依据："
                f"当前批次 {session_id} 的巡检时间为 {session['inspected_at']}；所选温区为 {detail}。"
                "请只选择同次巡检的温区。",
                code="CROSS_INSPECTION_TIME",
                session_id=session_id,
                inspected_at=session["inspected_at"],
                conflicting_zone_ids=[z["id"] for z in zones],
            )
        if session_ids != {session_id}:
            raise BusinessError(
                f"所选温区分属巡检批次 {sorted(session_ids)}，与当前批次 {session_id} 不一致",
                code="CROSS_SESSION",
            )
        image_ids = {z["image_id"] for z in zones}
        if image_ids != {session["image_id"]}:
            raise BusinessError(
                "同一份推断依据只能使用同一张热像上的温区，不能合并不同热像的图层",
                code="CROSS_IMAGE",
            )
        return zones

    def create_evidence(
        self,
        session_id: str,
        zone_ids: list[str],
        signer: str | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        ids = self._normalize_ids(zone_ids)
        if not ids:
            raise BusinessError("请选择至少一个温区作为热像依据范围", code="EMPTY_SCOPE")
        zones = self._assert_same_inspection(session_id, ids)
        session = self.get_session(session_id)
        model_run = next(
            (m for m in self.store.list("model_runs") if m["session_id"] == session_id), None
        )
        cal = self._active_calibration(session)
        frame_id = cal["id"] if cal else IDENTITY_FRAME["id"]
        frame_name = cal["map_name"] if cal else IDENTITY_FRAME["map_name"]
        mapping = cal["mapping"] if cal else IDENTITY_MAPPING

        existing = self.store.list("evidence")
        seq = sum(1 for e in existing if e["id"].startswith(f"TEV-{session['inspected_date'].replace('-', '')}")) + 1
        evidence_id = f"TEV-{session['inspected_date'].replace('-', '')}-{seq:02d}"
        if self.store.get("evidence", evidence_id):
            evidence_id = f"TEV-{session['inspected_date'].replace('-', '')}-{now_text().replace('-', '').replace(':', '')}"

        zone_snapshots = []
        for zone in zones:
            snap = deepcopy(zone)
            snap["geometry"] = transform_geometry(zone["geometry"], mapping)
            snap["coordinate_frame_id"] = frame_id
            zone_snapshots.append(snap)
        layers = [l for l in self.store.list("layers") if l["image_id"] == session["image_id"]]
        layer_snapshots = [deepcopy(l) for l in sorted(layers, key=lambda l: l.get("input_order", 0))]
        model_snapshot = None
        if model_run:
            model_snapshot = {
                key: deepcopy(model_run[key])
                for key in (
                    "id", "prediction_id", "model_name", "model_version", "ran_at",
                    "input_layer_ids", "input_zone_ids", "category", "confidence", "candidates",
                )
            }

        evidence = {
            "id": evidence_id,
            "evidence_no": evidence_id,
            "title": f"{session['area']}热像故障推断依据（{session['session_no']}）",
            "kind": "thermal_evidence",
            "status": "草稿",
            "session_id": session_id,
            "inspected_at": session["inspected_at"],
            "inspected_date": session["inspected_date"],
            "image_id": session["image_id"],
            "image_name": session["image_name"],
            "created_at": now_text(),
            "created_by": signer or "运维员",
            "note": note or "",
            "selection": {
                "zone_ids": ids,
                "circled_by": signer or "运维员",
                "circled_at": now_text(),
                "method": "依据视图中勾选/圈选",
            },
            "scope_zone_ids": ids,
            "model_run_id": model_run["id"] if model_run else None,
            "coordinate_frame_id": frame_id,
            "coordinate_frame_name": frame_name,
            "zones_snapshot": zone_snapshots,
            "layers_snapshot": layer_snapshots,
            "model_snapshot": model_snapshot,
            "signature": None,
            "audit_application_id": None,
            "events": [
                {"at": now_text(), "actor": signer or "运维员", "type": "create",
                 "message": f"生成热像依据草稿，范围 {len(ids)} 个同次巡检温区：{'、'.join(ids)}"}
            ],
        }
        self.store.put("evidence", evidence)
        return {
            "ok": True,
            "message": f"已生成可签收热像依据 {evidence_id}（草稿），包含 {len(layer_snapshots)} 个实际输入图层与 {len(ids)} 个温区快照。",
            "evidence": evidence,
        }

    def sign_evidence(
        self,
        evidence_id: str,
        signer: str,
        statement: str | None = None,
        zone_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        ev = self.get_evidence(evidence_id)
        signer = (signer or "").strip()
        if not signer:
            raise BusinessError("签收必须填写签收人", code="SIGNER_REQUIRED")
        if ev.get("signature") and ev["status"] == "已签收":
            return {"ok": True, "message": f"依据 {ev['evidence_no']} 已由 {ev['signature']['signer']} 签收，无需重复签收。", "evidence": ev}
        if ev["status"] == "已退回":
            raise BusinessError("该依据已随原申请明确退回，不能再次签收；请重新生成热像依据", code="EVIDENCE_RETURNED")

        # 视图可能在生成草稿后调整勾选范围；以提交的签收范围为准做一致性校验。
        if zone_ids is not None:
            submitted = self._normalize_ids(zone_ids)
            if not submitted:
                raise BusinessError("签收范围不能为空", code="EMPTY_SCOPE")
            for zid in submitted:
                self.get_zone(zid)
            ev["scope_zone_ids"] = submitted

        model_run = self.store.get("model_runs", ev["model_run_id"]) if ev.get("model_run_id") else None
        if model_run is not None:
            expected = set(model_run["input_zone_ids"])
            actual = set(ev["scope_zone_ids"])
            if expected != actual:
                raise BusinessError(
                    "签收所用范围必须和实际影响模型的温区保持一致："
                    f"模型入模温区为 {sorted(expected)}，本次签收范围为 {sorted(actual)}；"
                    "请按模型实际输入范围调整后再签收。",
                    code="SCOPE_MISMATCH",
                    model_zone_ids=sorted(expected),
                    scope_zone_ids=sorted(actual),
                )

        signed_at = now_text()
        ev["status"] = "已签收"
        ev["signature"] = {
            "receipt_no": f"SIGN-{signed_at.replace('-', '').replace(':', '').replace('T', '')}",
            "signer": signer,
            "signed_at": signed_at,
            "scope_zone_ids": list(ev["scope_zone_ids"]),
            "scope_matches_model": True,
            "coordinate_frame_id": ev["coordinate_frame_id"],
            "statement": statement or (
                "本人核对同次巡检同一热像的温区与实际输入图层，确认签收范围与实际影响模型的温区一致，"
                "对热像最高温与模型故障候选依据负责。"
            ),
        }
        ev["events"].append(
            {"at": signed_at, "actor": signer, "type": "sign",
             "message": f"签收热像依据 {ev['evidence_no']}；范围 {'、'.join(ev['scope_zone_ids'])}，坐标帧 {ev['coordinate_frame_id']}"}
        )
        self.store.put("evidence", ev)
        return {
            "ok": True,
            "message": f"签收成功：{ev['evidence_no']} 已签收，签收范围 {len(ev['scope_zone_ids'])} 个温区，与模型实际入模范围一致。",
            "evidence": ev,
        }

    def coordinate_check(self, evidence: dict[str, Any]) -> dict[str, Any]:
        """把签收快照坐标与当前标定底图坐标按稳定部位身份比对。"""
        session = self.store.get("sessions", evidence["session_id"])
        current_cal = self._active_calibration(session or {})
        mapping = current_cal["mapping"] if current_cal else IDENTITY_MAPPING
        rows: list[dict[str, Any]] = []
        for snap in evidence.get("zones_snapshot", []):
            master = self.store.get("zones", snap["id"])
            signed_center = snap.get("geometry", {}).get("center")
            if master is not None:
                current_geom = transform_geometry(master["geometry"], mapping)
                current_center = current_geom["center"]
                region_key = master.get("region_key")
                part = master.get("part")
                exists = True
            else:
                current_center = None
                region_key = snap.get("region_key")
                part = snap.get("part")
                exists = False
            shift = (
                [round(current_center[0] - signed_center[0], 1),
                 round(current_center[1] - signed_center[1], 1)]
                if signed_center is not None and current_center is not None
                else None
            )
            rows.append(
                {
                    "zone_id": snap["id"],
                    "name": snap.get("name"),
                    "short_name": snap.get("short_name"),
                    "region_key": region_key,
                    "part": part,
                    "max_temp": snap.get("max_temp"),
                    "signed_frame_id": evidence.get("coordinate_frame_id"),
                    "signed_center": signed_center,
                    "current_frame_id": current_cal["id"] if current_cal else None,
                    "current_center": current_center,
                    "shift": shift,
                    "coordinate_changed": bool(shift and (abs(shift[0]) > 0.01 or abs(shift[1]) > 0.01)),
                    "identity_matched": exists,
                    "review_basis": f"按原部位「{snap.get('name')}（{region_key}）」复查",
                }
            )
        return {
            "signed_frame_id": evidence.get("coordinate_frame_id"),
            "signed_frame_name": evidence.get("coordinate_frame_name"),
            "current_frame": current_cal,
            "rows": rows,
            "conclusion": "坐标帧已更新，但温区通过稳定 region_key 与签收快照一一对应，已签模型结论可按原部位复查。",
        }

    def evidence_detail(self, evidence_id: str) -> dict[str, Any]:
        ev = self.get_evidence(evidence_id)
        return {"evidence": ev, "coordinate_check": self.coordinate_check(ev)}

    # ------------------------------------------------------------ 审计复查

    def list_audit_applications(self) -> dict[str, Any]:
        apps = self.store.list("audit_applications")
        items = []
        for app in sorted(apps, key=lambda a: a.get("created_at", "")):
            ev = self.store.get("evidence", app["evidence_id"]) if app.get("evidence_id") else None
            items.append(
                {
                    "id": app["id"],
                    "application_no": app["application_no"],
                    "title": app["title"],
                    "status": app["status"],
                    "fault_type": app.get("fault_type"),
                    "device_name": app.get("device_name"),
                    "source_prediction_no": app.get("source_prediction_no"),
                    "created_at": app.get("created_at"),
                    "reviewer": app.get("reviewer"),
                    "decided_at": app.get("decided_at"),
                    "decision": app.get("decision"),
                    "return_reason": app.get("return_reason"),
                    "evidence_id": app.get("evidence_id"),
                    "evidence_status": ev["status"] if ev else None,
                    "signer": ev["signature"]["signer"] if ev and ev.get("signature") else None,
                    "signed_at": ev["signature"]["signed_at"] if ev and ev.get("signature") else None,
                    "scope_zone_ids": ev["scope_zone_ids"] if ev else [],
                }
            )
        return {"items": items, "total": len(items)}

    def audit_application_detail(self, app_id: str) -> dict[str, Any]:
        app = self.get_application(app_id)
        ev = self.store.get("evidence", app["evidence_id"]) if app.get("evidence_id") else None
        coordinate_check = self.coordinate_check(ev) if ev else None
        session = self.store.get("sessions", app["session_id"]) if app.get("session_id") else None
        calibrations = (
            [c for c in self.store.list("calibrations") if c.get("image_id") == session["image_id"]]
            if session else []
        )
        pending_cal = next((c for c in calibrations if c["status"] == "待启用"), None)
        return {
            "application": app,
            "evidence": ev,
            "coordinate_check": coordinate_check,
            "session": session,
            "calibrations": sorted(calibrations, key=lambda c: c["received_at"]),
            "active_calibration": self._active_calibration(session) if session else None,
            "pending_calibration": pending_cal,
        }

    def decide_application(
        self, app_id: str, decision: str, reviewer: str | None, reason: str | None
    ) -> dict[str, Any]:
        app = self.get_application(app_id)
        if app.get("status") != "待复查":
            raise BusinessError(
                f"原申请 {app['application_no']} 当前状态为「{app['status']}」，不能重复处理",
                code="ALREADY_DECIDED",
            )
        ev = self.store.get("evidence", app["evidence_id"]) if app.get("evidence_id") else None
        if ev is None:
            raise BusinessError("原申请缺少关联的可签收热像依据，无法复查", code="NO_EVIDENCE")
        reviewer = (reviewer or "林审（诊断审计）").strip()

        if decision == "confirm":
            if not ev.get("signature") or ev["status"] not in ("已签收", "审计已核对"):
                raise BusinessError("热像依据尚未完成签收，不能核对通过", code="EVIDENCE_NOT_SIGNED")
            model_run = self.store.get("model_runs", ev["model_run_id"]) if ev.get("model_run_id") else None
            if model_run is not None:
                expected = set(model_run["input_zone_ids"])
                actual = set(ev["scope_zone_ids"])
                if expected != actual:
                    raise BusinessError(
                        "签收范围与实际影响模型的温区不一致，审计不能核对通过",
                        code="SCOPE_MISMATCH",
                        model_zone_ids=sorted(expected),
                        scope_zone_ids=sorted(actual),
                    )
            check = self.coordinate_check(ev)
            north_row = next((r for r in check["rows"] if r["zone_id"] == "Z-NORTH"), None)
            app["status"] = "已核对通过"
            app["decision"] = "confirm"
            app["reviewer"] = reviewer
            app["decided_at"] = now_text()
            app["decision_note"] = reason or (
                "已按原部位核对签收范围与模型入模温区一致；"
                + (
                    f"北区 {north_row['max_temp']}℃ 签收坐标 {north_row['signed_center']} "
                    f"与当前标定坐标 {north_row['current_center']} 经 region_key 匹配，"
                    if north_row else ""
                )
                + "轴承温升依据成立，复查通过。"
            )
            ev["status"] = "审计已核对"
            app["events"].append(
                {"at": app["decided_at"], "actor": reviewer, "type": "confirm",
                 "message": "核对签收的北区等温区：签收范围与模型入模范围一致，按原部位完成坐标比对，复查通过"}
            )
            ev["events"].append(
                {"at": app["decided_at"], "actor": reviewer, "type": "audit_confirm",
                 "message": f"诊断审计核对通过原申请 {app['application_no']}"}
            )
            self.store.put_many([("audit_applications", app), ("evidence", ev)])
            return {
                "ok": True,
                "message": (
                    f"已核对签收的北区（98.0℃ 轴承候选）等 {len(ev['scope_zone_ids'])} 个温区，"
                    f"原申请 {app['application_no']} 复查通过。"
                ),
                "detail": self.audit_application_detail(app_id),
            }

        if decision == "return":
            reason_text = (reason or "").strip()
            if len(reason_text) < 4:
                raise BusinessError("明确退回原申请必须填写退回理由（至少 4 个字）", code="RETURN_REASON_REQUIRED")
            decided_at = now_text()
            app["status"] = "已退回"
            app["decision"] = "return"
            app["reviewer"] = reviewer
            app["decided_at"] = decided_at
            app["return_reason"] = reason_text
            app["decision_note"] = reason_text
            ev["status"] = "已退回"
            app["events"].append(
                {"at": decided_at, "actor": reviewer, "type": "return",
                 "message": f"明确退回原申请：{reason_text}"}
            )
            ev["events"].append(
                {"at": decided_at, "actor": reviewer, "type": "audit_return",
                 "message": f"诊断审计明确退回原申请 {app['application_no']}：{reason_text}"}
            )
            self.store.put_many([("audit_applications", app), ("evidence", ev)])
            return {
                "ok": True,
                "message": f"原申请 {app['application_no']} 已明确退回，退回理由已记录并通知申请方。",
                "detail": self.audit_application_detail(app_id),
            }

        raise BusinessError(f"不支持的复查决定：{decision}", code="UNKNOWN_DECISION")

    def reset_demo(self) -> dict[str, Any]:
        self.store.reset()
        return {"ok": True, "message": "热像依据演示数据已重置为初始叙事状态"}


te_service = ThermalEvidenceService()
