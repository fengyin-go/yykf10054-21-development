/** 热像依据子域接口：同次巡检温区、图层图表、签收依据与审计复查。 */
import { request } from './client'

export type ZoneGeometry = {
  bbox: { x: number; y: number; w: number; h: number }
  polygon: [number, number][]
  center: [number, number]
}

export type ThermalZone = {
  id: string
  region_key: string
  name: string
  short_name: string
  part: string
  session_id: string
  image_id: string
  coordinate_frame_id: string | null
  max_temp: number
  baseline_temp: number
  rise: number
  threshold: number
  level: string
  anomaly: boolean
  heat_color: string
  geometry: ZoneGeometry
  base_geometry?: ZoneGeometry
  coordinate_frame_id_current?: string | null
  note?: string
}

export type ChartPoint = { x: number; t: number }
export type BarItem = {
  zone_id: string
  name: string
  max_temp: number
  baseline_temp?: number
  rise?: number
}
export type LayerChart =
  | { kind: 'line'; title: string; x_label: string; y_label: string; domain: [number, number]; points: ChartPoint[] }
  | { kind: 'bar'; title: string; x_label: string; y_label: string; domain: [number, number]; threshold?: number; items: BarItem[] }

export type ThermalLayer = {
  id: string
  name: string
  kind: string
  layer_category: string
  input_order: number
  image_id: string
  source: string
  coordinate_frame_id: string | null
  unit: string
  default_visible: boolean
  chart: LayerChart
  description?: string
}

export type Calibration = {
  id: string
  calibration_no: string
  map_name: string
  version: string
  image_id: string
  calibrated_at: string
  received_at: string
  status: string
  frame: { width: number; height: number }
  mapping: { scale: number; dx: number; dy: number }
  note: string
}

export type Candidate = {
  id: string
  rank: number
  component: string
  fault_type: string
  related_zone_id: string
  max_temp: number
  baseline_temp: number
  rise: number
  rise_threshold: number
  score: number
  reason: string
}

export type ModelRun = {
  id: string
  prediction_id: string
  prediction_no: string
  model_name: string
  model_version: string
  ran_at: string
  session_id: string
  image_id: string
  device_id: string
  input_layer_ids: string[]
  input_zone_ids: string[]
  scope_rule: string
  category: string
  confidence: number
  candidates: Candidate[]
}

export type Signature = {
  receipt_no: string
  signer: string
  signed_at: string
  scope_zone_ids: string[]
  scope_matches_model: boolean
  coordinate_frame_id: string
  statement: string
}

export type EvidenceEvent = { at: string; actor: string; type: string; message: string }

export type Evidence = {
  id: string
  evidence_no: string
  title: string
  kind: string
  status: string
  session_id: string
  inspected_at: string
  inspected_date: string
  image_id: string
  image_name: string
  created_at: string
  created_by: string
  note?: string
  selection: { zone_ids: string[]; circled_by: string; circled_at: string; method?: string; note?: string }
  scope_zone_ids: string[]
  model_run_id: string | null
  coordinate_frame_id: string
  coordinate_frame_name: string
  zones_snapshot: ThermalZone[]
  layers_snapshot: ThermalLayer[]
  model_snapshot: Pick<ModelRun, 'id' | 'model_name' | 'model_version' | 'category' | 'confidence' | 'input_layer_ids' | 'input_zone_ids' | 'candidates'> | null
  signature: Signature | null
  audit_application_id: string | null
  events: EvidenceEvent[]
}

export type Session = {
  id: string
  session_no: string
  title: string
  device_id: string
  device_name: string
  area: string
  inspected_at: string
  inspected_date: string
  inspector: string
  image_id: string
  image_no?: string
  image_name: string
  image_width: number
  image_height: number
  active_calibration_id: string | null
  note: string
}

export type SessionSummary = Session & {
  zone_count: number
  anomaly_count: number
  max_temp: number | null
  north_max_temp: number | null
  selected_zone_ids: string[]
  evidence_id: string | null
  evidence_status: string | null
}

export type Selection = {
  id: string
  session_id: string
  image_id: string
  zone_ids: string[]
  circled_by: string
  circled_at: string
  method: string
  note?: string
}

export type SessionDetail = {
  session: Session
  calibrations: Calibration[]
  active_calibration: Calibration | null
  zones: ThermalZone[]
  layers: ThermalLayer[]
  selection: Selection | null
  model_run: ModelRun | null
  evidence: Evidence | null
  audit_applications: AuditApplication[]
  rules: Record<string, string>
}

export type CoordinateRow = {
  zone_id: string
  name: string
  short_name?: string
  region_key: string
  part?: string
  max_temp: number
  signed_frame_id: string
  signed_center: [number, number] | null
  current_frame_id: string | null
  current_center: [number, number] | null
  shift: [number, number] | null
  coordinate_changed: boolean
  identity_matched: boolean
  review_basis: string
}

export type CoordinateCheck = {
  signed_frame_id: string
  signed_frame_name: string
  current_frame: Calibration | null
  rows: CoordinateRow[]
  conclusion: string
}

export type AuditApplication = {
  id: string
  application_no: string
  title: string
  module?: string
  audit_no?: string
  source_prediction_id: string
  source_prediction_no: string
  device_id: string
  device_name: string
  fault_type: string
  summary: string
  session_id: string
  evidence_id: string
  status: '待复查' | '已核对通过' | '已退回' | string
  created_at: string
  created_by: string
  reviewer: string | null
  decided_at: string | null
  decision: 'confirm' | 'return' | null
  decision_note: string | null
  return_reason: string | null
  events: EvidenceEvent[]
}

export type AuditApplicationSummary = AuditApplication & {
  evidence_status: string | null
  signer: string | null
  signed_at: string | null
  scope_zone_ids: string[]
}

export type AuditDetail = {
  application: AuditApplication
  evidence: Evidence | null
  coordinate_check: CoordinateCheck | null
  session: Session | null
  calibrations: Calibration[]
  active_calibration: Calibration | null
  pending_calibration: Calibration | null
}

export type ApiActionResult<T = unknown> = {
  ok: boolean
  message: string
  code?: string
  [key: string]: unknown
} & T

async function send<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await request(path, init)
  const payload = (await response.json().catch(() => ({}))) as T & { ok?: boolean; message?: string }
  if (!response.ok && typeof payload === 'object' && payload !== null && 'message' in payload) {
    throw new Error(String((payload as { message: string }).message))
  }
  return payload as T
}

function postJson<T>(path: string, body: unknown): Promise<T> {
  return send<T>(path, { method: 'POST', body: JSON.stringify(body) })
}

export const thermalEvidenceApi = {
  listSessions: () => send<{ items: SessionSummary[]; total: number }>('/api/thermal-evidence/sessions'),
  sessionDetail: (sessionId: string) =>
    send<SessionDetail>(`/api/thermal-evidence/sessions/${encodeURIComponent(sessionId)}`),
  saveSelection: (sessionId: string, zoneIds: string[], circledBy: string) =>
    postJson<ApiActionResult<{ selection: Selection }>>(
      `/api/thermal-evidence/sessions/${encodeURIComponent(sessionId)}/selection`,
      { zone_ids: zoneIds, circled_by: circledBy },
    ),
  zoneDiagnosis: (zoneId: string) =>
    send<{ zone: ThermalZone; model_run: ModelRun | null; candidates: Candidate[] }>(
      `/api/thermal-evidence/zones/${encodeURIComponent(zoneId)}/diagnosis`,
    ),
  applyCalibration: (calibrationId: string) =>
    postJson<ApiActionResult<{ active_calibration: Calibration; coordinate_moves: CoordinateRow[] }>>(
      `/api/thermal-evidence/calibrations/${encodeURIComponent(calibrationId)}/apply`,
      {},
    ),
  createEvidence: (sessionId: string, zoneIds: string[], signer: string) =>
    postJson<ApiActionResult<{ evidence: Evidence }>>('/api/thermal-evidence/evidence', {
      session_id: sessionId,
      zone_ids: zoneIds,
      signer,
    }),
  signEvidence: (evidenceId: string, signer: string, zoneIds?: string[]) =>
    postJson<ApiActionResult<{ evidence: Evidence }>>(
      `/api/thermal-evidence/evidence/${encodeURIComponent(evidenceId)}/sign`,
      { signer, zone_ids: zoneIds },
    ),
  listAuditApplications: () =>
    send<{ items: AuditApplicationSummary[]; total: number }>('/api/thermal-evidence/audit-applications'),
  auditApplicationDetail: (applicationId: string) =>
    send<AuditDetail>(`/api/thermal-evidence/audit-applications/${encodeURIComponent(applicationId)}`),
  decide: (applicationId: string, decision: 'confirm' | 'return', reviewer: string, reason?: string) =>
    postJson<ApiActionResult<{ detail: AuditDetail }>>(
      `/api/thermal-evidence/audit-applications/${encodeURIComponent(applicationId)}/decide`,
      { decision, reviewer, reason },
    ),
}
