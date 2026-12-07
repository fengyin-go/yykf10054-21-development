"""热像依据场景示例数据。

数据围绕同一条验收叙事组织：

* 2026-12-07 上午的同一次巡检（INS-20261207-AM）在同一热像上圈选了两个温区：
  北区驱动端轴承温区 Z-NORTH（最高 98.0℃，温升 +32℃）与东区联轴器温区 Z-EAST；
* 模型实际输入三个图层、两个温区，给出轴承故障候选（北区 98℃ 相关）；
* 运维员在重新标定底图送达前已按 V1 坐标帧签收依据 TEV-20261207-01；
* 10:05 重新标定底图 CAL-20261207-V2 送达，复查开始后再更新标定，坐标迁移但部位身份不变；
* 诊断审计原申请 AUD-APP-20261207-01 关联该签收依据，可核对通过或明确退回；
* 另有 2026-12-06 不同巡检时间的西区温区 Z-WEST-OLD，用于验证跨时间禁并。
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

# ---------------------------------------------------------------- 巡检批次

SESSION_MAIN: dict[str, Any] = {
    "id": "INS-20261207-AM",
    "session_no": "XJ-20261207-01",
    "title": "北区1号循环水泵机组·同次巡检热像",
    "device_id": "EQ-BNORTH-PUMP-01",
    "device_name": "北区1号循环水泵机组",
    "area": "北区",
    "inspected_at": "2026-12-07T09:12:00",
    "inspected_date": "2026-12-07",
    "inspector": "周岭（运维员）",
    "image_id": "THERM-IMG-20261207-01",
    "image_no": "THER-20261207-01",
    "image_name": "北区机组红外热像_20261207_0912.png",
    "image_width": 640,
    "image_height": 480,
    "active_calibration_id": "CAL-20261120-V1",
    "note": "同一次巡检连续拍摄的多片温区共用本批次与巡检时间；推断依据只允许使用本批次温区。",
}

SESSION_OTHER_DAY: dict[str, Any] = {
    "id": "INS-20261206-PM",
    "session_no": "XJ-20261206-03",
    "title": "西区输送管廊·昨日巡检热像",
    "device_id": "EQ-WEST-PIPE-02",
    "device_name": "西区输送管廊",
    "area": "西区",
    "inspected_at": "2026-12-06T16:40:00",
    "inspected_date": "2026-12-06",
    "inspector": "周岭（运维员）",
    "image_id": "THERM-IMG-20261206-02",
    "image_no": "THER-20261206-02",
    "image_name": "西区管廊红外热像_20261206_1640.png",
    "image_width": 640,
    "image_height": 480,
    "active_calibration_id": None,
    "note": "不同巡检时间的温区，不能与 2026-12-07 北区批次叠进同一份推断依据。",
}

# ---------------------------------------------------------------- 标定底图

CAL_V1: dict[str, Any] = {
    "id": "CAL-20261120-V1",
    "calibration_no": "CAL-20261120-V1",
    "map_name": "北区机组标定底图 V1（原始坐标帧）",
    "version": "v1",
    "image_id": "THERM-IMG-20261207-01",
    "calibrated_at": "2026-11-20T14:00:00",
    "received_at": "2026-11-20T14:00:00",
    "status": "现行",
    "frame": {"width": 640, "height": 480},
    # 温区几何在 V1 帧中录入；V1 映射为恒等。
    "mapping": {"scale": 1.0, "dx": 0.0, "dy": 0.0},
    "note": "首次标定底图；已签收依据 TEV-20261207-01 的坐标快照固定在该坐标帧。",
}

CAL_V2: dict[str, Any] = {
    "id": "CAL-20261207-V2",
    "calibration_no": "CAL-20261207-V2",
    "map_name": "北区机组重新标定底图 V2（复查前送达）",
    "version": "v2",
    "image_id": "THERM-IMG-20261207-01",
    "calibrated_at": "2026-12-07T10:00:00",
    "received_at": "2026-12-07T10:05:00",
    "status": "待启用",
    "frame": {"width": 640, "height": 480},
    # 重新标定带来的坐标平移：同一部位在新底图上的坐标整体迁移。
    "mapping": {"scale": 1.0, "dx": 20.0, "dy": -16.0},
    "note": "复查开始前收到的重新标定底图；更新标定后温区坐标变化，但 region_key 对应的原部位不变。",
}

# ---------------------------------------------------------------- 温区

Z_NORTH: dict[str, Any] = {
    "id": "Z-NORTH",
    "region_key": "LOC-NORTH-DRIVE-BEARING",
    "name": "北区·驱动端轴承温区",
    "short_name": "北区",
    "part": "驱动端轴承（北区轴承座）",
    "session_id": "INS-20261207-AM",
    "image_id": "THERM-IMG-20261207-01",
    "coordinate_frame_id": "CAL-20261120-V1",
    "max_temp": 98.0,
    "baseline_temp": 66.0,
    "rise": 32.0,
    "threshold": 85.0,
    "level": "严重异常",
    "anomaly": True,
    "heat_color": "#ef4444",
    "geometry": {
        "bbox": {"x": 120, "y": 70, "w": 150, "h": 120},
        "polygon": [[120, 70], [270, 70], [270, 190], [120, 190]],
        "center": [195, 130],
    },
    "note": "最高温度 98.0℃，为本次巡检最高温，异常图层峰值与轴承座重合。",
}

Z_EAST: dict[str, Any] = {
    "id": "Z-EAST",
    "region_key": "LOC-EAST-COUPLING",
    "name": "东区·联轴器温区",
    "short_name": "东区",
    "part": "联轴器（东区传动位）",
    "session_id": "INS-20261207-AM",
    "image_id": "THERM-IMG-20261207-01",
    "coordinate_frame_id": "CAL-20261120-V1",
    "max_temp": 79.5,
    "baseline_temp": 64.0,
    "rise": 15.5,
    "threshold": 78.0,
    "level": "异常",
    "anomaly": True,
    "heat_color": "#f97316",
    "geometry": {
        "bbox": {"x": 330, "y": 150, "w": 120, "h": 100},
        "polygon": [[330, 150], [450, 150], [450, 250], [330, 250]],
        "center": [390, 200],
    },
    "note": "运维员与北区温区在同一热像上一并圈选，同为模型实际入模温区。",
}

Z_SOUTH: dict[str, Any] = {
    "id": "Z-SOUTH",
    "region_key": "LOC-SOUTH-MOTOR-SHELL",
    "name": "南区·电机壳体温区",
    "short_name": "南区",
    "part": "电机壳体（南区）",
    "session_id": "INS-20261207-AM",
    "image_id": "THERM-IMG-20261207-01",
    "coordinate_frame_id": "CAL-20261120-V1",
    "max_temp": 71.2,
    "baseline_temp": 62.5,
    "rise": 8.7,
    "threshold": 80.0,
    "level": "关注",
    "anomaly": False,
    "heat_color": "#facc15",
    "geometry": {
        "bbox": {"x": 250, "y": 300, "w": 140, "h": 90},
        "polygon": [[250, 300], [390, 300], [390, 390], [250, 390]],
        "center": [320, 345],
    },
    "note": "未被圈选、未纳入本次模型推断范围。",
}

Z_WEST_OLD: dict[str, Any] = {
    "id": "Z-WEST-OLD",
    "region_key": "LOC-WEST-FLANGE",
    "name": "西区·管廊法兰温区",
    "short_name": "西区",
    "part": "管廊法兰（西区）",
    "session_id": "INS-20261206-PM",
    "image_id": "THERM-IMG-20261206-02",
    "coordinate_frame_id": None,
    "max_temp": 95.2,
    "baseline_temp": 60.0,
    "rise": 35.2,
    "threshold": 85.0,
    "level": "严重异常",
    "anomaly": True,
    "heat_color": "#dc2626",
    "geometry": {
        "bbox": {"x": 80, "y": 200, "w": 130, "h": 110},
        "polygon": [[80, 200], [210, 200], [210, 310], [80, 310]],
        "center": [145, 255],
    },
    "note": "属于 2026-12-06 另一次巡检，禁止与 2026-12-07 北区温区并入同一份依据。",
}

ZONES: list[dict[str, Any]] = [Z_NORTH, Z_EAST, Z_SOUTH, Z_WEST_OLD]

# ---------------------------------------------------------------- 实际输入图层

PROFILE_POINTS: list[dict[str, float]] = [
    {"x": 0, "t": 38.0}, {"x": 40, "t": 40.0}, {"x": 80, "t": 44.0},
    {"x": 120, "t": 52.0}, {"x": 140, "t": 68.0}, {"x": 160, "t": 82.0},
    {"x": 180, "t": 93.0}, {"x": 195, "t": 98.0}, {"x": 210, "t": 94.0},
    {"x": 230, "t": 80.0}, {"x": 250, "t": 64.0}, {"x": 270, "t": 55.0},
    {"x": 300, "t": 58.0}, {"x": 320, "t": 66.0}, {"x": 340, "t": 72.0},
    {"x": 360, "t": 77.0}, {"x": 390, "t": 79.5}, {"x": 420, "t": 74.0},
    {"x": 450, "t": 63.0}, {"x": 480, "t": 55.0}, {"x": 520, "t": 50.0},
    {"x": 560, "t": 47.0}, {"x": 600, "t": 44.0}, {"x": 640, "t": 42.0},
]

LAYER_GRID: dict[str, Any] = {
    "id": "L-THERM-GRID",
    "name": "红外热像温度图层",
    "kind": "thermal_grid",
    "layer_category": "实际输入图层",
    "input_order": 1,
    "image_id": "THERM-IMG-20261207-01",
    "source": "热像仪实际采集的辐射温度矩阵（模型实际输入）",
    "coordinate_frame_id": "CAL-20261120-V1",
    "unit": "℃",
    "default_visible": True,
    "chart": {
        "kind": "line",
        "title": "沿扫描线的实际温度采样曲线",
        "x_label": "像元横坐标",
        "y_label": "温度(℃)",
        "domain": [30.0, 105.0],
        "points": PROFILE_POINTS,
    },
    "description": "以图表展示实际输入的红外温度图层，北区位置出现 98.0℃ 峰值。",
}

LAYER_ANOMALY: dict[str, Any] = {
    "id": "L-ANOMALY",
    "name": "异常区域图层",
    "kind": "anomaly",
    "layer_category": "异常图层（热像病灶）",
    "input_order": 2,
    "image_id": "THERM-IMG-20261207-01",
    "source": "由热像已有「最高温度」「异常区域」字段生成的病灶轮廓图层",
    "coordinate_frame_id": "CAL-20261120-V1",
    "unit": "℃",
    "default_visible": False,
    "chart": {
        "kind": "bar",
        "title": "异常图层覆盖温区的最高温",
        "x_label": "温区",
        "y_label": "最高温度(℃)",
        "domain": [0.0, 110.0],
        "threshold": 85.0,
        "items": [
            {"zone_id": "Z-NORTH", "name": "北区", "max_temp": 98.0, "baseline_temp": 66.0, "rise": 32.0},
            {"zone_id": "Z-EAST", "name": "东区", "max_temp": 79.5, "baseline_temp": 64.0, "rise": 15.5},
            {"zone_id": "Z-SOUTH", "name": "南区", "max_temp": 71.2, "baseline_temp": 62.5, "rise": 8.7},
        ],
    },
    "description": "巡检人员打开后可在热像上查看热像病灶轮廓，并与模型故障结果逐区对应。",
}

LAYER_STATS: dict[str, Any] = {
    "id": "L-ZONE-STATS",
    "name": "温区最高温统计图层",
    "kind": "zone_stats",
    "layer_category": "实际输入图层",
    "input_order": 3,
    "image_id": "THERM-IMG-20261207-01",
    "source": "各温区最高温度统计（模型入模特征层）",
    "coordinate_frame_id": "CAL-20261120-V1",
    "unit": "℃",
    "default_visible": True,
    "chart": {
        "kind": "bar",
        "title": "各温区最高温与基线对比",
        "x_label": "温区",
        "y_label": "温度(℃)",
        "domain": [0.0, 110.0],
        "items": [
            {"zone_id": "Z-NORTH", "name": "北区", "max_temp": 98.0, "baseline_temp": 66.0},
            {"zone_id": "Z-EAST", "name": "东区", "max_temp": 79.5, "baseline_temp": 64.0},
            {"zone_id": "Z-SOUTH", "name": "南区", "max_temp": 71.2, "baseline_temp": 62.5},
        ],
    },
    "description": "列出同次巡检各温区的最高温与基线，供签收范围核对。",
}

LAYERS: list[dict[str, Any]] = [LAYER_GRID, LAYER_ANOMALY, LAYER_STATS]

# ---------------------------------------------------------------- 圈选

SELECTION_MAIN: dict[str, Any] = {
    "id": "INS-20261207-AM",
    "session_id": "INS-20261207-AM",
    "image_id": "THERM-IMG-20261207-01",
    "zone_ids": ["Z-NORTH", "Z-EAST"],
    "circled_by": "周岭（运维员）",
    "circled_at": "2026-12-07T09:40:00",
    "method": "在同一热像上手动圈选两个温区",
    "note": "运维员已圈选同一热像上的两个温区；复查开始前收到重新标定底图。",
}

# ---------------------------------------------------------------- 模型运行

MODEL_RUN_MAIN: dict[str, Any] = {
    "id": "MR-THERM-20261207-01",
    "prediction_id": "PRED-THERM-20261207-01",
    "prediction_no": "PRED-THERM-20261207-01",
    "model_name": "热像温升故障诊断模型",
    "model_version": "thermal-rise-cls v3.2",
    "ran_at": "2026-12-07T09:52:00",
    "session_id": "INS-20261207-AM",
    "image_id": "THERM-IMG-20261207-01",
    "device_id": "EQ-BNORTH-PUMP-01",
    "input_layer_ids": ["L-THERM-GRID", "L-ANOMALY", "L-ZONE-STATS"],
    "input_zone_ids": ["Z-NORTH", "Z-EAST"],
    "scope_rule": "仅纳入同一次巡检（巡检时间 2026-12-07 09:12）同一热像上的温区；来自不同巡检时间的温区不得叠进同一份推断依据。",
    "category": "轴承故障",
    "confidence": 0.86,
    "candidates": [
        {
            "id": "C-BEARING-DRIVE-01",
            "rank": 1,
            "component": "北区驱动端轴承",
            "fault_type": "轴承故障",
            "related_zone_id": "Z-NORTH",
            "max_temp": 98.0,
            "baseline_temp": 66.0,
            "rise": 32.0,
            "rise_threshold": 25.0,
            "score": 0.86,
            "reason": "选择北区 98.0℃ 温区：最高温较基线 66.0℃ 温升 +32.0℃，超过轴承温升阈值 25℃；异常图层高温轮廓与驱动端轴承座部位重合，诊断给出相关温升的轴承首选候选。",
        },
        {
            "id": "C-BEARING-NONDRIVE-02",
            "rank": 2,
            "component": "北区非驱动端轴承",
            "fault_type": "轴承故障",
            "related_zone_id": "Z-NORTH",
            "max_temp": 98.0,
            "baseline_temp": 66.0,
            "rise": 32.0,
            "rise_threshold": 25.0,
            "score": 0.61,
            "reason": "同一北区高温温区覆盖非驱动端轴承座轮廓，温升特征一致，列为轴承故障次选候选，建议复查时同步测振核对。",
        },
        {
            "id": "C-COUPLING-03",
            "rank": 3,
            "component": "东区联轴器",
            "fault_type": "联轴器对中异常",
            "related_zone_id": "Z-EAST",
            "max_temp": 79.5,
            "baseline_temp": 64.0,
            "rise": 15.5,
            "rise_threshold": 12.0,
            "score": 0.47,
            "reason": "同次巡检第二个入模温区东区 79.5℃、温升 +15.5℃，超过联轴器温差阈值，给出联轴器对中异常候选。",
        },
    ],
}

# ---------------------------------------------------------------- 已签收依据

def _build_seed_evidence() -> dict[str, Any]:
    """用上面的主数据组装已签收依据，保证快照与温区/图层/模型一致。"""
    scope_ids = ["Z-NORTH", "Z-EAST"]
    zone_snapshots = [deepcopy(next(z for z in ZONES if z["id"] == zid)) for zid in scope_ids]
    layer_snapshots = [deepcopy(layer) for layer in LAYERS]
    model_snapshot = {
        key: deepcopy(MODEL_RUN_MAIN[key])
        for key in (
            "id", "prediction_id", "model_name", "model_version", "ran_at",
            "input_layer_ids", "input_zone_ids", "category", "confidence", "candidates",
        )
    }
    return {
        "id": "TEV-20261207-01",
        "evidence_no": "TEV-20261207-01",
        "title": "北区机组轴承故障·可签收热像依据（同次巡检）",
        "kind": "thermal_evidence",
        "status": "已签收",
        "session_id": "INS-20261207-AM",
        "inspected_at": "2026-12-07T09:12:00",
        "inspected_date": "2026-12-07",
        "image_id": "THERM-IMG-20261207-01",
        "image_name": "北区机组红外热像_20261207_0912.png",
        "created_at": "2026-12-07T09:55:00",
        "created_by": "周岭（运维员）",
        "selection": deepcopy(SELECTION_MAIN),
        "scope_zone_ids": scope_ids,
        "model_run_id": "MR-THERM-20261207-01",
        "coordinate_frame_id": "CAL-20261120-V1",
        "coordinate_frame_name": "北区机组标定底图 V1（原始坐标帧）",
        "zones_snapshot": zone_snapshots,
        "layers_snapshot": layer_snapshots,
        "model_snapshot": model_snapshot,
        "signature": {
            "receipt_no": "SIGN-20261207-0001",
            "signer": "周岭（运维员）",
            "signed_at": "2026-12-07T09:58:00",
            "scope_zone_ids": scope_ids,
            "scope_matches_model": True,
            "coordinate_frame_id": "CAL-20261120-V1",
            "statement": (
                "已核对同次巡检同一热像上圈选的北区、东区两个温区及实际输入的三个图层；"
                "签收范围与实际影响模型的温区完全一致，对北区 98.0℃（温升 +32℃）对应的轴承故障候选依据负责。"
            ),
        },
        "audit_application_id": "AUD-APP-20261207-01",
        "events": [
            {"at": "2026-12-07T09:55:00", "actor": "周岭（运维员）", "type": "create",
             "message": "基于同次巡检圈选的两个温区与模型运行 MR-THERM-20261207-01 生成热像依据草稿"},
            {"at": "2026-12-07T09:58:00", "actor": "周岭（运维员）", "type": "sign",
             "message": "签收热像依据 TEV-20261207-01；范围 Z-NORTH、Z-EAST，坐标帧 CAL-20261120-V1"},
        ],
    }


EVIDENCE_MAIN: dict[str, Any] = _build_seed_evidence()

# ---------------------------------------------------------------- 审计原申请

AUDIT_APP_MAIN: dict[str, Any] = {
    "id": "AUD-APP-20261207-01",
    "application_no": "AUD-REV-20261207-01",
    "title": "北区 98℃ 轴承温升预测·故障复查原申请",
    "module": "audit",
    "audit_no": "AUDI-THERM-20261207-01",
    "source_prediction_id": "PRED-THERM-20261207-01",
    "source_prediction_no": "PRED-THERM-20261207-01",
    "device_id": "EQ-BNORTH-PUMP-01",
    "device_name": "北区1号循环水泵机组",
    "fault_type": "轴承故障",
    "summary": (
        "北区温区最高 98.0℃、较基线温升 +32.0℃，模型给出驱动端/非驱动端轴承候选；"
        "运维员已在同一热像圈选两个温区并签收热像依据 TEV-20261207-01。"
        "复查开始前收到重新标定底图 CAL-20261207-V2，申请诊断审计按原部位核对签收依据。"
    ),
    "session_id": "INS-20261207-AM",
    "evidence_id": "TEV-20261207-01",
    "status": "待复查",
    "created_at": "2026-12-07T10:20:00",
    "created_by": "诊断预测转审计",
    "reviewer": None,
    "decided_at": None,
    "decision": None,
    "decision_note": None,
    "return_reason": None,
    "events": [
        {"at": "2026-12-07T10:20:00", "actor": "系统", "type": "create",
         "message": "诊断审计创建故障复查原申请 AUD-APP-20261207-01，关联可签收热像依据 TEV-20261207-01"},
    ],
}

# 集合名 -> 种子文档（主键为文档 id）。
SEED_DOCS: dict[str, list[dict[str, Any]]] = {
    "sessions": [SESSION_MAIN, SESSION_OTHER_DAY],
    "calibrations": [CAL_V1, CAL_V2],
    "zones": ZONES,
    "layers": LAYERS,
    "selections": [SELECTION_MAIN],
    "model_runs": [MODEL_RUN_MAIN],
    "evidence": [EVIDENCE_MAIN],
    "audit_applications": [AUDIT_APP_MAIN],
}
