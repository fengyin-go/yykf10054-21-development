<template>
  <section class="audit-view" data-testid="audit-review-view">
    <header class="au-head">
      <div>
        <h2>诊断审计 · 热像依据故障复查</h2>
        <p class="au-sub">
          审计使用可签收的热像依据处理故障复查：从原申请打开同次巡检的已选温区，
          核对签收范围与模型入模范围；重新标定后按原部位比对坐标，可核对通过或明确退回原申请。
        </p>
      </div>
      <RouterLink class="btn" to="/thermal-evidence" data-testid="goto-thermal-view">返回热像依据视图</RouterLink>
    </header>

    <div v-if="pageError" class="au-alert error" role="alert" data-testid="audit-page-error">{{ pageError }}</div>
    <div v-else-if="loadingList" class="au-loading" role="status">正在读取诊断审计原申请…</div>

    <div class="au-layout">
      <!-- 原申请列表 -->
      <aside class="au-list-panel au-panel">
        <h3>故障复查原申请（{{ apps.length }}）</h3>
        <ul class="app-list">
          <li v-for="app in apps" :key="app.id">
            <button
              type="button"
              class="app-item"
              :class="{ active: selectedId === app.id }"
              :data-testid="`audit-app-${app.id}`"
              @click="openApp(app.id)"
            >
              <div class="app-item-top">
                <span class="app-no">{{ app.application_no }}</span>
                <span class="status-badge" :class="statusClass(app.status)" :data-testid="`app-status-${app.id}`">{{ app.status }}</span>
              </div>
              <strong class="app-title">{{ app.title }}</strong>
              <div class="app-meta">{{ app.device_name }} ｜ {{ app.fault_type }} ｜ 预测 {{ app.source_prediction_no }}</div>
              <div class="app-meta">依据 {{ app.evidence_id }} ｜ 签收：{{ app.signer ?? '未签收' }}</div>
              <span class="open-evidence-link" :data-testid="`open-evidence-${app.id}`">打开热像依据与已选温区 →</span>
            </button>
          </li>
        </ul>
        <p v-if="!apps.length && !loadingList" class="empty-state">暂无诊断审计复查申请</p>
      </aside>

      <!-- 复查详情 -->
      <main class="au-detail" v-if="detail">
        <div class="au-panel detail-head-panel" data-testid="audit-detail">
          <div class="detail-head">
            <div>
              <div class="detail-title-row">
                <h3>{{ detail.application.application_no }} · {{ detail.application.title }}</h3>
                <span class="status-badge" :class="statusClass(detail.application.status)">{{ detail.application.status }}</span>
              </div>
              <p class="au-meta">
                审计编号 {{ detail.application.audit_no }} ｜ 设备 {{ detail.application.device_name }}
                ｜ 来源预测 {{ detail.application.source_prediction_no }} ｜ 创建 {{ formatTime(detail.application.created_at) }}
              </p>
              <p class="app-summary">{{ detail.application.summary }}</p>
            </div>
          </div>
        </div>

        <!-- 签收依据 + 已选温区 -->
        <article class="au-panel">
          <h3>签收的热像依据与已选温区</h3>
          <div v-if="detail.evidence" class="ev-summary" data-testid="audit-evidence-summary">
            <div class="ev-line">
              <span class="ev-label">依据编号</span>
              <strong>{{ detail.evidence.evidence_no }}</strong>
              <span class="status-badge" :class="statusClass(detail.evidence.status)">{{ detail.evidence.status }}</span>
              <span class="ev-label">同次巡检时间</span>
              <span data-testid="audit-session-time">{{ detail.evidence.inspected_at.replace('T', ' ') }}</span>
            </div>
            <div v-if="detail.evidence.signature" class="ev-line">
              <span class="ev-label">签收</span>
              <span data-testid="audit-signer">{{ detail.evidence.signature.signer }} ｜ {{ formatTime(detail.evidence.signature.signed_at) }}</span>
              <span class="ev-label">签收范围</span>
              <span class="scope-chips" data-testid="audit-signed-scope">
                <span v-for="zid in detail.evidence.signature.scope_zone_ids" :key="zid" class="scope-chip">
                  {{ zoneShort(zid) }}（{{ zoneTemp(zid) }}℃）
                </span>
              </span>
            </div>
            <p v-if="detail.evidence.signature" class="ev-statement">{{ detail.evidence.signature.statement }}</p>
            <p v-else class="te-hint">该依据尚未签收，不能用于审计核对。</p>
          </div>
          <p v-else class="empty-state">原申请未关联热像依据</p>
        </article>

        <!-- 标定与坐标核对 -->
        <article class="au-panel calibration-panel" data-testid="calibration-panel">
          <h3>重新标定底图与原部位坐标核对</h3>
          <div class="cal-card">
            <div class="cal-info">
              <p class="au-meta">
                当前现行底图：
                <strong data-testid="active-calibration">{{ detail.active_calibration?.map_name ?? '未标定' }}</strong>
                （{{ detail.active_calibration?.id ?? '—' }}）
              </p>
              <p v-if="detail.pending_calibration" class="cal-pending" data-testid="pending-calibration">
                复查开始前收到重新标定底图：{{ detail.pending_calibration.map_name }}
                （{{ detail.pending_calibration.id }}，送达 {{ formatTime(detail.pending_calibration.received_at) }}）。
                更新后温区坐标迁移，已签结论仍按原部位复查。
              </p>
              <p v-else class="cal-applied" data-testid="calibration-applied">
                已应用重新标定（{{ detail.active_calibration?.id }}）；签收快照坐标保持不变，下表按稳定部位身份比对当前坐标。
              </p>
            </div>
            <button
              class="btn primary"
              type="button"
              data-testid="apply-calibration"
              :disabled="applying || !detail.pending_calibration"
              @click="applyCalibration"
            >
              {{ applying ? '更新中…' : detail.pending_calibration ? '更新标定底图' : '标定已是最新' }}
            </button>
          </div>

          <div v-if="detail.coordinate_check" class="table-scroll">
            <table class="data-table coord-table" data-testid="coordinate-table">
              <thead>
                <tr>
                  <th>原部位（稳定标识）</th>
                  <th>最高温</th>
                  <th>签收坐标帧 / 中心</th>
                  <th>当前坐标帧 / 中心</th>
                  <th>位移</th>
                  <th>部位核对</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="row in detail.coordinate_check.rows"
                  :key="row.zone_id"
                  :data-testid="`coordinate-row-${row.zone_id}`"
                  :data-moved="row.coordinate_changed ? 'true' : 'false'"
                >
                  <td>
                    <strong>{{ row.name }}</strong>
                    <div class="region-key">{{ row.region_key }}<br />{{ row.part }}</div>
                  </td>
                  <td><strong class="temp-hot">{{ row.max_temp }}℃</strong></td>
                  <td>
                    <div class="frame-id">{{ row.signed_frame_id }}</div>
                    <span class="mono">{{ formatCenter(row.signed_center) }}</span>
                  </td>
                  <td>
                    <div class="frame-id">{{ row.current_frame_id ?? '未标定' }}</div>
                    <span class="mono">{{ formatCenter(row.current_center) }}</span>
                  </td>
                  <td>
                    <span v-if="row.shift" class="shift" :class="{ moved: row.coordinate_changed }">
                      {{ row.coordinate_changed ? `Δ(${row.shift[0]}, ${row.shift[1]})` : '未移动' }}
                    </span>
                  </td>
                  <td>
                    <span class="match-tag" :class="row.identity_matched ? 'ok' : 'bad'">
                      {{ row.identity_matched ? '✓ 同一原部位' : '✗ 身份未匹配' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
            <p class="coord-conclusion" data-testid="coordinate-conclusion">{{ detail.coordinate_check.conclusion }}</p>
          </div>
        </article>

        <!-- 复查决定 -->
        <article class="au-panel decision-panel" data-testid="decision-panel">
          <h3>诊断审计处理</h3>
          <template v-if="isPending">
            <label class="reviewer-field">
              <span>审计员</span>
              <input v-model="reviewer" data-testid="reviewer-input" placeholder="诊断审计人员姓名" />
            </label>
            <div class="decision-actions">
              <button
                class="btn primary confirm-btn"
                type="button"
                data-testid="audit-confirm"
                :disabled="deciding !== null"
                @click="decide('confirm')"
              >
                {{ deciding === 'confirm' ? '核对中…' : '核对签收的北区，复查通过' }}
              </button>
              <div class="return-box">
                <textarea
                  v-model="returnReason"
                  data-testid="return-reason"
                  rows="3"
                  placeholder="明确退回原申请必须填写理由，例如：重新标定后需补测振动或签收范围存疑…"
                ></textarea>
                <button
                  class="btn danger"
                  type="button"
                  data-testid="audit-return"
                  :disabled="deciding !== null"
                  @click="decide('return')"
                >
                  {{ deciding === 'return' ? '退回中…' : '明确退回原申请' }}
                </button>
              </div>
            </div>
            <p v-if="actionError" class="au-alert error inline" role="alert" data-testid="decision-error">{{ actionError }}</p>
            <p v-if="actionOk" class="au-alert ok inline" role="status" data-testid="decision-ok">{{ actionOk }}</p>
          </template>
          <div v-else class="decision-done" data-testid="decision-done">
            <p class="done-line">
              处理结论：
              <span class="status-badge" :class="statusClass(detail.application.status)">{{ detail.application.status }}</span>
              <span v-if="detail.application.reviewer">审计员 {{ detail.application.reviewer }}</span>
              <span v-if="detail.application.decided_at">｜ {{ formatTime(detail.application.decided_at) }}</span>
            </p>
            <p v-if="detail.application.decision_note" class="done-note" data-testid="decision-note">{{ detail.application.decision_note }}</p>
          </div>

          <details class="event-timeline" open>
            <summary>审计与依据流转记录（{{ detail.application.events.length + (detail.evidence?.events.length ?? 0) }}）</summary>
            <ul class="event-list">
              <li v-for="(event, idx) in timelineEvents" :key="`${event.at}-${idx}`">
                <span class="event-time">{{ formatTime(event.at) }}</span>
                <span class="event-actor">{{ event.actor }}</span>
                <span class="event-msg">{{ event.message }}</span>
              </li>
            </ul>
          </details>
        </article>
      </main>

      <div v-else-if="!loadingDetail" class="au-panel empty-detail">
        请从左侧选择一份诊断审计原申请，打开其关联的热像依据与已选温区。
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import {
  thermalEvidenceApi,
  type AuditApplicationSummary,
  type AuditDetail,
  type EvidenceEvent,
} from '@/api/thermal-evidence'

const route = useRoute()

const apps = ref<AuditApplicationSummary[]>([])
const loadingList = ref(false)
const pageError = ref('')
const selectedId = ref<string>(String(route.query.app ?? 'AUD-APP-20261207-01'))
const detail = ref<AuditDetail | null>(null)
const loadingDetail = ref(false)
const applying = ref(false)
const deciding = ref<'confirm' | 'return' | null>(null)
const reviewer = ref('林审（诊断审计）')
const returnReason = ref('')
const actionError = ref('')
const actionOk = ref('')

const isPending = computed(() => detail.value?.application.status === '待复查')

const timelineEvents = computed<EvidenceEvent[]>(() => {
  if (!detail.value) return []
  const appEvents = detail.value.application.events ?? []
  const evEvents = detail.value.evidence?.events ?? []
  return [...appEvents, ...evEvents].sort((a, b) => (a.at < b.at ? -1 : a.at > b.at ? 1 : 0))
})

function statusClass(status: string): string {
  if (status === '已核对通过' || status === '已签收' || status === '现行') return 'st-ok'
  if (status === '已退回') return 'st-bad'
  if (status === '待复查' || status === '待启用' || status === '草稿') return 'st-pending'
  return 'st-neutral'
}

function formatTime(s?: string | null): string {
  if (!s) return '—'
  return s.replace('T', ' ').slice(0, 16)
}

function formatCenter(center: [number, number] | null): string {
  if (!center) return '—'
  return `[${center[0]}, ${center[1]}]`
}

function zoneShort(zoneId: string): string {
  const row = detail.value?.coordinate_check?.rows.find((r) => r.zone_id === zoneId)
  if (row?.short_name) return row.short_name
  const snap = detail.value?.evidence?.zones_snapshot.find((z) => z.id === zoneId)
  return snap?.short_name ?? zoneId
}

function zoneTemp(zoneId: string): number | string {
  const row = detail.value?.coordinate_check?.rows.find((r) => r.zone_id === zoneId)
  if (row) return row.max_temp
  const snap = detail.value?.evidence?.zones_snapshot.find((z) => z.id === zoneId)
  return snap?.max_temp ?? '—'
}

async function loadApps(preserveSelection = true): Promise<void> {
  loadingList.value = true
  pageError.value = ''
  try {
    const result = await thermalEvidenceApi.listAuditApplications()
    apps.value = result.items
    if (!preserveSelection || !selectedId.value) {
      selectedId.value = result.items[0]?.id ?? ''
    }
  } catch (error) {
    pageError.value = error instanceof Error ? error.message : '审计申请列表读取失败'
  } finally {
    loadingList.value = false
  }
}

async function openApp(appId: string): Promise<void> {
  selectedId.value = appId
  loadingDetail.value = true
  actionError.value = ''
  actionOk.value = ''
  try {
    detail.value = await thermalEvidenceApi.auditApplicationDetail(appId)
  } catch (error) {
    pageError.value = error instanceof Error ? error.message : '审计详情读取失败'
    detail.value = null
  } finally {
    loadingDetail.value = false
  }
}

async function applyCalibration(): Promise<void> {
  const pending = detail.value?.pending_calibration
  if (!pending) return
  applying.value = true
  actionError.value = ''
  actionOk.value = ''
  try {
    const result = await thermalEvidenceApi.applyCalibration(pending.id)
    actionOk.value = result.message
    await openApp(selectedId.value)
    await loadApps()
  } catch (error) {
    actionError.value = error instanceof Error ? error.message : '标定更新失败'
  } finally {
    applying.value = false
  }
}

async function decide(decision: 'confirm' | 'return'): Promise<void> {
  if (!selectedId.value) return
  if (decision === 'return' && returnReason.value.trim().length < 4) {
    actionError.value = '明确退回原申请必须填写退回理由（至少 4 个字）'
    return
  }
  deciding.value = decision
  actionError.value = ''
  actionOk.value = ''
  try {
    const result = await thermalEvidenceApi.decide(
      selectedId.value,
      decision,
      reviewer.value,
      decision === 'return' ? returnReason.value : undefined,
    )
    actionOk.value = result.message
    detail.value = result.detail
    returnReason.value = ''
    await loadApps()
  } catch (error) {
    actionError.value = error instanceof Error ? error.message : '复查决定提交失败'
  } finally {
    deciding.value = null
  }
}

onMounted(async () => {
  await loadApps(false)
  if (selectedId.value) await openApp(selectedId.value)
})
</script>

<style scoped>
.au-view { display: flex; flex-direction: column; gap: 14px; }
.au-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
.au-head h2 { margin: 0 0 6px; }
.au-sub { margin: 0; color: var(--muted); font-size: 13px; max-width: 820px; line-height: 1.7; }
.au-alert { border-radius: 8px; padding: 10px 14px; font-size: 13px; }
.au-alert.error { background: #fef3f2; border: 1px solid #fecdca; color: #b42318; }
.au-alert.ok { background: #ecfdf3; border: 1px solid #abefc6; color: #067647; }
.au-alert.inline { margin-top: 10px; }
.au-loading { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 28px; text-align: center; color: var(--muted); }

.au-layout { display: grid; grid-template-columns: 340px minmax(0, 1fr); gap: 14px; align-items: start; }
.au-panel { background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 16px; box-shadow: 0 1px 2px rgb(16 42 32 / 4%); }
.au-panel h3 { margin: 0 0 12px; font-size: 16px; color: #192e27; }
.au-list-panel { position: sticky; top: 16px; max-height: calc(100dvh - 32px); overflow-y: auto; }
.app-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.app-item { width: 100%; text-align: left; border: 1px solid var(--border); border-radius: 10px; background: #fbfdfb; padding: 12px; cursor: pointer; font: inherit; display: flex; flex-direction: column; gap: 6px; }
.app-item:hover { border-color: #708c70; }
.app-item.active { border-color: #175849; box-shadow: 0 0 0 1px #175849 inset; background: #f1f6f2; }
.app-item-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.app-no { font-family: 'IBM Plex Mono', monospace; font-size: 12px; color: #50665e; }
.app-title { font-size: 14px; color: #192e27; line-height: 1.5; }
.app-meta { font-size: 12px; color: var(--muted); line-height: 1.6; }
.open-evidence-link { color: #175849; font-size: 12.5px; font-weight: 700; }

.au-detail { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.detail-title-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.detail-title-row h3 { margin: 0; font-size: 18px; }
.au-meta { font-size: 12.5px; color: var(--muted); margin: 6px 0 0; line-height: 1.7; }
.app-summary { margin: 10px 0 0; font-size: 13.5px; line-height: 1.8; color: #344e40; background: #f4f7f4; border-radius: 8px; padding: 10px 12px; }

.status-badge { display: inline-block; font-size: 12px; padding: 2px 10px; border-radius: 999px; white-space: nowrap; }
.st-ok { background: #d1fadf; color: #067647; }
.st-bad { background: #fee4e2; color: #b42318; }
.st-pending { background: #fef0c7; color: #b54708; }
.st-neutral { background: #e4e7ec; color: #475467; }

.ev-summary { display: flex; flex-direction: column; gap: 8px; }
.ev-line { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 13px; }
.ev-label { color: var(--muted); font-size: 12px; }
.scope-chips { display: inline-flex; flex-wrap: wrap; gap: 6px; }
.scope-chip { display: inline-block; background: #e6ede7; color: #163e32; border-radius: 999px; padding: 2px 10px; font-size: 12px; }
.ev-statement { margin: 4px 0 0; font-size: 12.5px; line-height: 1.8; color: #42574e; border-left: 3px solid #708c70; padding-left: 10px; }

.cal-card { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; background: #f8faf8; border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; margin-bottom: 12px; }
.cal-info { flex: 1; min-width: 260px; }
.cal-pending { margin: 8px 0 0; font-size: 13px; color: #92400e; background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 8px 10px; line-height: 1.7; }
.cal-applied { margin: 8px 0 0; font-size: 13px; color: #067647; line-height: 1.7; }

.coord-table { margin: 0; }
.coord-table td { font-size: 12.5px; vertical-align: top; }
.region-key { font-family: 'IBM Plex Mono', monospace; font-size: 11px; color: var(--muted); margin-top: 2px; }
.frame-id { white-space: nowrap; font-size: 12px; color: #344e40; }
.mono { font-family: 'IBM Plex Mono', monospace; font-size: 12px; color: #344e40; }
.temp-hot { color: #dc2626; }
.shift.moved { color: #b42318; font-weight: 700; font-family: 'IBM Plex Mono', monospace; }
.match-tag { display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12px; white-space: nowrap; }
.match-tag.ok { background: #d1fadf; color: #067647; }
.match-tag.bad { background: #fee4e2; color: #b42318; }
.coord-conclusion { margin: 10px 2px 0; font-size: 12.5px; color: #344e40; line-height: 1.7; }

.reviewer-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); max-width: 320px; margin-bottom: 12px; }
.reviewer-field input { padding: 8px 10px; border: 1px solid #9eafa4; border-radius: 6px; font: inherit; }
.decision-actions { display: flex; gap: 14px; align-items: stretch; flex-wrap: wrap; }
.confirm-btn { min-height: 44px; }
.return-box { flex: 1; min-width: 280px; display: flex; flex-direction: column; gap: 8px; }
.return-box textarea { width: 100%; box-sizing: border-box; border: 1px solid #9eafa4; border-radius: 8px; padding: 9px 11px; font: inherit; font-size: 13px; resize: vertical; }
.btn.danger { background: #b42318; border-color: #b42318; color: #fff; min-height: 40px; }
.btn.danger:disabled { opacity: 0.58; cursor: wait; }
.decision-done { background: #f4f7f4; border-radius: 10px; padding: 12px 14px; }
.done-line { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 0 0 6px; font-size: 14px; }
.done-note { margin: 0; font-size: 13px; line-height: 1.8; color: #344e40; white-space: pre-wrap; }

.event-timeline { margin-top: 16px; border-top: 1px dashed var(--border); padding-top: 10px; }
.event-timeline summary { cursor: pointer; font-size: 13px; font-weight: 700; color: #344e40; }
.event-list { list-style: none; margin: 10px 0 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.event-list li { display: grid; grid-template-columns: 132px 130px 1fr; gap: 10px; font-size: 12.5px; line-height: 1.6; padding: 8px 10px; background: #f8faf8; border-radius: 8px; }
.event-time { font-family: 'IBM Plex Mono', monospace; color: var(--muted); }
.event-actor { color: #163e32; font-weight: 600; }
.event-msg { color: #42574e; }
.empty-detail { text-align: center; color: var(--muted); padding: 40px 16px; }

@media (max-width: 1100px) {
  .au-layout { grid-template-columns: 1fr; }
  .au-list-panel { position: static; max-height: none; }
}
@media (max-width: 720px) {
  .event-list li { grid-template-columns: 1fr; gap: 2px; }
  .decision-actions { flex-direction: column; }
}
</style>
