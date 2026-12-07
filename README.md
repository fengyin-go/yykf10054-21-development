# 故障诊断台

本地分类模型根据设备运行参数和历史检修记录判断故障类型，展示判断依据并将低置信度预测交给人工研判。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 设备台账 | `device` | 设备 | 设备编号、设备名称、设备类型 |
| 运行参数 | `parameter` | 参数 | 参数编号、参数名称、当前数值 |
| 诊断模型 | `model` | 模型 | 模型版本、训练日期、准确率值 |
| 诊断预测 | `prediction` | 预测 | 预测编号、设备编号、预测故障 |
| 人工研判 | `review` | 研判 | 研判编号、原预测项、研判意见 |
| 维修记录 | `repair_log` | 维修记录 | 记录编号、故障类型、报修时间 |
| 传感器校准 | `sensor` | 传感器 | 传感器编号、安装位置、校准日期 |
| 趋势分析 | `trend` | 趋势 | 趋势编号、参数编号、变化方向 |
| 振动监测 | `vibration` | 振动 | 监测编号、振动频率、振幅数值 |
| 温度热像 | `thermal` | 温度 | 热像编号、最高温度、异常区域 |
| 润滑油分析 | `lubrication` | 润滑油 | 油样编号、采样日期、粘度数值 |
| 部件关联 | `component` | 部件 | 部件编号、部件名称、适用设备 |
| 训练样本 | `training` | 样本 | 样本编号、故障现象、标注类型 |
| 纠错记录 | `feedback` | 纠错 | 纠错编号、错误预测、正确故障 |
| 停机记录 | `downtime` | 停机 | 停机编号、设备编号、停机时长 |
| 诊断规则 | `rule` | 规则 | 规则编号、规则条件、故障类型 |
| 告警策略 | `alarm` | 告警 | 策略编号、告警级别、通知方式 |
| 检修计划 | `plan` | 计划 | 计划编号、设备编号、计划日期 |
| 可靠性指标 | `mtbf` | 可靠性 | 指标编号、MTBF值、MTTR值 |
| 诊断审计 | `audit` | 审计 | 审计编号、诊断时间、模型版本 |

## 热像依据与故障复查（新增专项视图）

通用 18 模块之外，`温度热像` 与 `诊断审计` 挂接了一条完整的「热像病灶 → 模型候选 → 可签收依据 → 审计复查」链路：

- 前端路由：
  - `/thermal-evidence` 热像病灶依据视图（侧边栏「热像依据视图」，或温度热像页顶部入口）；
  - `/audit-review` 诊断审计·热像复查（侧边栏「热像复查审计」，或诊断审计页顶部入口）。
- 后端路由前缀 `/api/thermal-evidence`，领域代码在 `backend/app/thermal_evidence/`（`seed.py` 叙事数据、`store.py` 文档存储、`service.py` 业务规则、`router.py` 接口），测试在 `backend/tests/test_thermal_evidence.py`。

验收叙事对应的种子数据（固定 id，便于自动化核对）：

| 对象 | id | 关键内容 |
| --- | --- | --- |
| 同次巡检批次 | `INS-20261207-AM` | 2026-12-07 09:12，北区1号循环水泵机组，同一热像 `THERM-IMG-20261207-01` |
| 温区 | `Z-NORTH` / `Z-EAST` / `Z-SOUTH` | 北区驱动端轴承 **98.0℃（基线 66，温升 +32）**、东区联轴器 79.5℃、南区 71.2℃ |
| 跨时间对照批次 | `INS-20261206-PM` + `Z-WEST-OLD` | 2026-12-06 西区 95.2℃，禁止并入 12-07 依据 |
| 实际输入图层 | `L-THERM-GRID` / `L-ANOMALY` / `L-ZONE-STATS` | 温度采样曲线、异常区域图层（含柱状图）、温区最高温统计 |
| 模型运行 | `MR-THERM-20261207-01` | `thermal-rise-cls v3.2`，入模温区恰为 `[Z-NORTH, Z-EAST]`；选北区可见两条**轴承故障**候选（0.86 / 0.61，温升 +32℃） |
| 重新标定底图 | `CAL-20261120-V1`（现行/签收帧）、`CAL-20261207-V2`（10:05 送达，平移 dx=20, dy=-16） | 更新标定后北区中心 `[195,130] → [215,114]`，`region_key` 不变 |
| 已签收依据 | `TEV-20261207-01` | 周岭 09:58 签收，范围 = 模型入模两温区，坐标快照固定在 V1 |
| 审计原申请 | `AUD-APP-20261207-01` | 状态「待复查」，关联上述依据 |

核心业务规则（均有测试覆盖）：

1. **同次巡检约束**：创建依据时校验所有温区属于同一巡检批次、同一巡检时间、同一热像；混入 `Z-WEST-OLD` 返回 `400 CROSS_INSPECTION_TIME`。
2. **签收范围一致**：签收时校验依据范围与模型 `input_zone_ids` 集合相等；只签北区会得到 `400 SCOPE_MISMATCH`（带回 `model_zone_ids` / `scope_zone_ids`）。
3. **坐标换帧可复查**：签收把几何与坐标帧快照进依据；`POST /calibrations/CAL-20261207-V2/apply` 只切换当前帧并计算迁移，不改写已签快照；审计详情的 `coordinate_check` 按 `region_key` 给出签收坐标 → 当前坐标与位移。
4. **审计两种结论**：`POST /audit-applications/AUD-APP-20261207-01/decide`，`decision=confirm` 核对签收北区并置「已核对通过」；`decision=return` 必须带 ≥4 字理由，置「已退回」；重复处理返回 `ALREADY_DECIDED`。
5. 演示回放：`POST /api/thermal-evidence/reset` 可把该子域恢复为初始叙事状态。

常用接口：`GET /api/thermal-evidence/sessions`、`GET /sessions/{id}`、`POST /sessions/{id}/selection`、
`GET /zones/{zone_id}/diagnosis`、`POST /evidence`、`POST /evidence/{id}/sign`、
`GET /evidence/{id}`、`GET /audit-applications`、`GET /audit-applications/{id}`、
`POST /audit-applications/{id}/decide`。

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
