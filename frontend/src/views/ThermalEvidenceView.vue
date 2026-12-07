<template>
  <section class="te-view" data-testid="thermal-evidence-view">
    <header class="te-head">
      <div class="te-head-text">
        <h2>热像病灶依据视图</h2>
        <p class="te-sub">
          在同次巡检的多片温区中打开异常图层：以图表展示模型实际输入的图层、列出各温区最高温，
          沿模型故障结果形成可签收的热像依据。
        </p>
      </div>
      <div class="te-head-actions">
        <label class="session-pick">
          <span>同次巡检批次</span>
          <select v-model="sessionId" data-testid="session-select" @change="onSessionChange">
            <option v-for="s in sessions" :key="s.id" :value="s.id">
              {{ s.area }} · {{ s.inspected_date }} {{ s.inspected_at.slice(11, 16) }} · {{ s.title }}
            </option>
          </select>
        </label>
        <button class="btn" data-testid="reload-session" type="button" @click="load">刷新数据</button>
      </div>
    </header>

    <div v-if="loadError" class="te-alert error" role="alert" data-testid="page-error">{{ loadError }}</div>
    <div v-else-if="loading" class="te-loading" role="status">正在加载热像图层、温区与模型结果…</div>

    <template v-else-if="detail">
      <div class="te-rulebar" data-testid="rule-bar">
        <span><b>同次巡检</b>：仅合并同一巡检时间、同一热像的温区</span>
        <span><b>签收范围</b>：必须与实际影响模型的温区一致</span>
        <span><b>坐标换帧</b>：已签结论按原部位复查，不被新标定改写</span>
      </div>

      <div v-if="sessionId === 'INS-20261206-PM'" class="te-alert warn" data-testid="other-day-notice">
        该批次巡检时间为 {{ formatTime(detail.session.inspected_at) }}，与北区 2026-12-07 批次不是同一次巡检；
        这里的西区温区不能叠进北区的推断依据。
      </div>

      <div class="te-layout">
        <div class="te-main">
          <!-- 热像底图 + 异常图层 -->
          <article class="te-panel map-panel">
            <div class="te-panel-head">
              <div>
                <h3>热像底图与异常图层</h3>
                <p class="te-meta">
                  {{ detail.session.image_name }} ｜ 巡检时间 {{ formatTime(detail.session.inspected_at) }}
                  ｜ {{ detail.session.inspector }} ｜ 现行标定：{{ activeCalName }}
                </p>
              </div>
              <button class="btn primary" data-testid="open-anomaly-layer" type="button" @click="openAnomalyLayer">
                打开异常图层
              </button>
            </div>

            <div class="layer-chips" role="group" aria-label="实际输入图层开关">
              <button
                v-for="layer in detail.layers"
                :key="layer.id"
                type="button"
                class="layer-chip"
                :class="{ on: layerVisible[layer.id] }"
                :data-testid="`layer-toggle-${layer.id}`"
                :aria-pressed="layerVisible[layer.id] ? 'true' : 'false'"
                @click="toggleLayer(layer.id)"
              >
                <span class="chip-dot" :class="`kind-${layer.kind}`"></span>
                {{ layer.name }}
                <em>{{ layerVisible[layer.id] ? '已显示' : '已隐藏' }}</em>
              </button>
              <span v-if="!detail.layers.length" class="te-hint">该巡检批次暂无实际输入图层</span>
            </div>

            <div class="map-frame" :data-calibration="detail.active_calibration?.id ?? 'none'">
              <svg
                class="thermal-svg"
                :viewBox="`0 0 ${W} ${H}`"
                role="img"
                aria-label="热像图与温区异常图层"
                data-testid="thermal-map"
              >
                <defs>
                  <linearGradient id="te-base-bg" x1="0" y1="0" x2="1" y2="1">
                    <stop offset="0%" stop-color="#0a1020" />
                    <stop offset="55%" stop-color="#16233f" />
                    <stop offset="100%" stop-color="#2a1a2e" />
                  </linearGradient>
                  <radialGradient
                    v-for="z in detail.zones"
                    :id="`heat-${z.id}`"
                    :key="`grad-${z.id}`"
                    cx="50%"
                    cy="50%"
                    r="50%"
                  >
                    <stop offset="0%" :stop-color="z.heat_color" stop-opacity="0.95" />
                    <stop offset="45%" :stop-color="z.heat_color" stop-opacity="0.55" />
                    <stop offset="100%" :stop-color="z.heat_color" stop-opacity="0" />
                  </radialGradient>
                  <linearGradient id="profile-area" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stop-color="#175849" stop-opacity="0.35" />
                    <stop offset="100%" stop-color="#175849" stop-opacity="0.02" />
                  </linearGradient>
                </defs>

                <rect :width="W" :height="H" fill="url(#te-base-bg)" />
                <g class="map-grid" stroke="#ffffff" stroke-opacity="0.08">
                  <line v-for="x in gridX" :key="`gx-${x}`" :x1="x" y1="0" :x2="x" :y2="H" />
                  <line v-for="y in gridY" :key="`gy-${y}`" x1="0" :y1="y" :x2="W" :y2="y" />
                </g>

                <g v-if="layerVisible['L-THERM-GRID']">
                  <ellipse
                    v-for="z in detail.zones"
                    :key="`heat-${z.id}`"
                    :cx="z.geometry.center[0]"
                    :cy="z.geometry.center[1]"
                    :rx="z.geometry.bbox.w * 0.95"
                    :ry="z.geometry.bbox.h * 0.95"
                    :fill="`url(#heat-${z.id})`"
                  />
                </g>

                <g v-if="layerVisible['L-ANOMALY']" class="anomaly-layer">
                  <polygon
                    v-for="z in detail.zones"
                    :key="`poly-${z.id}`"
                    :points="polygonPoints(z)"
                    :fill="z.heat_color"
                    :fill-opacity="isSelected(z.id) ? 0.34 : 0.16"
                    :stroke="z.heat_color"
                    :stroke-width="isSelected(z.id) ? 3.5 : 1.6"
                    :stroke-dasharray="isSelected(z.id) ? '0' : '6 4'"
                    class="zone-polygon"
                    :class="{ selected: isSelected(z.id), active: activeZoneId === z.id }"
                    :data-testid="`zone-polygon-${z.id}`"
                    @click="onZoneClick(z)"
                  />
                </g>

                <rect
                  v-for="z in detail.zones"
                  :key="`hit-${z.id}`"
                  :x="z.geometry.bbox.x"
                  :y="z.geometry.bbox.y"
                  :width="z.geometry.bbox.w"
                  :height="z.geometry.bbox.h"
                  fill="transparent"
                  class="zone-hit"
                  :data-testid="`zone-hit-${z.id}`"
                  @click="onZoneClick(z)"
                />

                <g v-for="z in selectedZones" :key="`ring-${z.id}`" pointer-events="none">
                  <rect
                    :x="z.geometry.bbox.x - 6"
                    :y="z.geometry.bbox.y - 6"
                    :width="z.geometry.bbox.w + 12"
                    :height="z.geometry.bbox.h + 12"
                    fill="none"
                    stroke="#fde047"
                    stroke-width="2"
                    stroke-dasharray="8 5"
                    rx="6"
                  />
                </g>

                <g v-if="layerVisible['L-ZONE-STATS']" class="zone-labels" pointer-events="none">
                  <g v-for="z in detail.zones" :key="`label-${z.id}`">
                    <rect
                      :x="z.geometry.bbox.x"
                      :y="z.geometry.bbox.y - 26"
                      width="126"
                      height="22"
                      rx="4"
                      fill="#0b1220"
                      fill-opacity="0.72"
                    />
                    <text
                      :x="z.geometry.bbox.x + 8"
                      :y="z.geometry.bbox.y - 11"
                      fill="#ffffff"
                      font-size="13"
                      font-weight="700"
                    >
                      {{ z.short_name }} {{ z.max_temp }}℃
                    </text>
                  </g>
                </g>

                <text x="12" :y="H - 12" fill="#cbd5e1" font-size="12">
                  坐标帧：{{ detail.active_calibration?.map_name ?? '未标定（录入坐标）' }}
                </text>
              </svg>
              <div class="map-legend">
                <span><i class="lg-dot" style="background: #ef4444"></i>严重异常 ≥85℃</span>
                <span><i class="lg-dot" style="background: #f97316"></i>异常</span>
                <span><i class="lg-dot" style="background: #facc15"></i>关注</span>
                <span class="map-tip">点击温区可圈选/取消；黄色虚线框为已圈选温区</span>
              </div>
            </div>
          </article>

          <!-- 图表 + 温区最高温清单 -->
          <article class="te-panel charts-panel">
            <div class="te-panel-head">
              <div>
                <h3>实际输入图层图表</h3>
                <p class="te-meta">图表即模型实际输入的图层数据；下表列出同次巡检各温区的最高温与温升。</p>
              </div>
            </div>
            <div class="chart-grid">
              <figure class="chart-card" data-testid="zone-temp-chart">
                <figcaption>{{ barTitle }}</figcaption>
                <svg viewBox="0 0 560 240" class="chart-svg" role="img" aria-label="各温区最高温柱状图">
                  <line :x1="BAR_M.l" :y1="BAR_M.t + BAR_H - BAR_M.b" :x2="560 - BAR_M.r" :y2="BAR_M.t + BAR_H - BAR_M.b" stroke="#cfdbd5" />
                  <line
                    v-if="barThreshold !== null"
                    :x1="BAR_M.l"
                    :x2="560 - BAR_M.r"
                    :y1="barY(barThreshold)"
                    :y2="barY(barThreshold)"
                    stroke="#b42318"
                    stroke-dasharray="6 4"
                  />
                  <text v-if="barThreshold !== null" :x="560 - BAR_M.r" :y="barY(barThreshold) - 5" text-anchor="end" class="chart-threshold-text">
                    异常阈值 {{ barThreshold }}℃
                  </text>
                  <g v-for="(item, i) in barItems" :key="item.zone_id">
                    <rect
                      :x="barX(i)"
                      :y="barY(item.max_temp)"
                      :width="barWidth()"
                      :height="barHeight(item.max_temp)"
                      :fill="barColor(item.max_temp)"
                      rx="3"
                      class="bar-rect"
                      :data-testid="`bar-${item.zone_id}`"
                    >
                      <title>{{ item.name }}：最高 {{ item.max_temp }}℃</title>
                    </rect>
                    <text :x="barX(i) + barWidth() / 2" :y="barY(item.max_temp) - 6" text-anchor="middle" class="bar-value-text">
                      {{ item.max_temp }}
                    </text>
                    <text :x="barX(i) + barWidth() / 2" :y="240 - 16" text-anchor="middle" class="bar-label-text">
                      {{ item.name }}
                    </text>
                  </g>
                  <text :x="BAR_M.l" :y="14" class="chart-axis-text">℃</text>
                </svg>
              </figure>

              <figure class="chart-card" data-testid="profile-chart">
                <figcaption>{{ profileTitle }}</figcaption>
                <svg viewBox="0 0 560 240" class="chart-svg" role="img" aria-label="红外温度图层采样曲线">
                  <g>
                    <g v-for="tick in lineTicks" :key="`tick-${tick}`">
                      <line :x1="LINE_M.l" :x2="560 - LINE_M.r" :y1="lineY(tick)" :y2="lineY(tick)" stroke="#e3ebe6" />
                      <text :x="LINE_M.l - 8" :y="lineY(tick) + 4" text-anchor="end" class="chart-axis-text">{{ tick }}</text>
                    </g>
                  </g>
                  <path :d="areaPath" fill="url(#profile-area)" />
                  <path :d="linePath" fill="none" stroke="#175849" stroke-width="2.5" stroke-linejoin="round" />
                  <circle :cx="lineX(peak.x)" :cy="lineY(peak.t)" r="5" fill="#dc2626" stroke="#fff" stroke-width="2" />
                  <text :x="lineX(peak.x) + 8" :y="lineY(peak.t) - 8" class="peak-text">北区峰值 {{ peak.t }}℃</text>
                  <text :x="LINE_M.l" :y="232" class="chart-axis-text">像元横坐标 →</text>
                </svg>
              </figure>
            </div>

            <div class="table-scroll">
              <table class="data-table zone-table" data-testid="zone-max-table">
                <thead>
                  <tr>
                    <th>温区</th><th>对应部位</th><th>最高温</th><th>基线</th><th>温升</th><th>阈值</th><th>状态</th><th>圈选</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="z in detail.zones"
                    :key="z.id"
                    :data-testid="`zone-row-${z.id}`"
                    :class="{ active: activeZoneId === z.id }"
                    @click="activeZoneId = z.id"
                  >
                    <td>
                      <button class="link" type="button" :data-testid="`select-zone-${z.id}`" @click.stop="onZoneClick(z)">{{ z.name }}</button>
                    </td>
                    <td>{{ z.part }}</td>
                    <td><strong :class="tempClass(z.max_temp)">{{ z.max_temp }}℃</strong></td>
                    <td>{{ z.baseline_temp }}℃</td>
                    <td class="rise-cell">+{{ z.rise }}℃</td>
                    <td>{{ z.threshold }}℃</td>
                    <td><span class="level-tag" :class="levelClass(z.level)">{{ z.level }}</span></td>
                    <td>{{ isSelected(z.id) ? '已圈选' : '未圈选' }}</td>
                  </tr>
                  <tr v-if="!detail.zones.length">
                    <td colspan="8" class="empty-state">该批次暂无温区数据</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </article>
        </div>

        <aside class="te-side">
          <!-- 圈选 -->
          <article class="te-panel side-panel">
            <h3>同次巡检温区圈选</h3>
            <p class="te-meta">
              已圈选 <b data-testid="selected-count">{{ selectedZoneIds.length }}</b> 个同一热像上的温区
              <span v-if="selectionSavedAt">（已保存 {{ selectionSavedAt }}）</span>
            </p>
            <ul class="zone-pick-list">
              <li v-for="z in detail.zones" :key="z.id">
                <button
                  type="button"
                  class="zone-pick"
                  :class="{ picked: isSelected(z.id), active: activeZoneId === z.id }"
                  :data-testid="`pick-zone-${z.id}`"
                  @click="onZoneClick(z)"
                >
                  <span class="pick-check">{{ isSelected(z.id) ? '✓' : '' }}</span>
                  <span class="pick-name">{{ z.short_name }} · {{ z.part }}</span>
                  <span class="pick-temp">{{ z.max_temp }}℃</span>
                </button>
              </li>
            </ul>
            <p class="te-hint">选择「北区 98.0℃」温区，可在下方诊断面板看到相关温升的轴承候选。</p>
          </article>

          <!-- 诊断候选 -->
          <article class="te-panel side-panel diagnosis-panel" data-testid="diagnosis-panel">
            <h3>模型诊断 · 温升候选</h3>
            <template v-if="detail.model_run">
              <p class="model-meta">
                {{ detail.model_run.model_name }} {{ detail.model_run.model_version }}
                ｜ 结论 <b>{{ detail.model_run.category }}</b>（置信 {{ detail.model_run.confidence }}）
              </p>
              <p class="active-zone-line" data-testid="active-zone-line">
                当前核对温区：<strong>{{ activeZone?.name ?? '—' }}</strong>
                <span v-if="activeZone">（{{ activeZone.max_temp }}℃，温升 +{{ activeZone.rise }}℃）</span>
              </p>
              <div
                v-for="c in activeCandidates"
                :key="c.id"
                class="candidate-card"
                :data-testid="`candidate-card-${c.id}`"
                :data-fault="c.fault_type"
                :data-zone="c.related_zone_id"
              >
                <div class="cand-head">
                  <span class="cand-rank">#{{ c.rank }}</span>
                  <strong>{{ c.component }}</strong>
                  <span class="fault-tag" :class="c.fault_type.includes('轴承') ? 'bearing' : 'other'">{{ c.fault_type }}</span>
                  <span class="cand-score">{{ (c.score * 100).toFixed(0) }}%</span>
                </div>
                <div class="cand-metrics">
                  最高 {{ c.max_temp }}℃ ｜ 基线 {{ c.baseline_temp }}℃ ｜
                  温升 <b class="up">+{{ c.rise }}℃</b>（阈值 {{ c.rise_threshold }}℃）
                </div>
                <p class="cand-reason">{{ c.reason }}</p>
              </div>
              <p v-if="!activeCandidates.length" class="empty-state">
                该温区没有直接关联的模型候选，请选择北区温区查看轴承候选。
              </p>
              <details class="model-input">
                <summary>
                  模型实际输入范围（{{ detail.model_run.input_zone_ids.length }} 个温区 /
                  {{ detail.model_run.input_layer_ids.length }} 个图层）
                </summary>
                <p>{{ detail.model_run.scope_rule }}</p>
                <p class="scope-line">
                  入模温区：
                  <span v-for="zid in detail.model_run.input_zone_ids" :key="zid" class="scope-chip model">{{ zoneShort(zid) }}</span>
                </p>
                <p class="scope-line">
                  入模图层：
                  <span v-for="lid in detail.model_run.input_layer_ids" :key="lid" class="scope-chip model">{{ layerName(lid) }}</span>
                </p>
              </details>
            </template>
            <p v-else class="empty-state">该巡检批次暂无模型运行结果，不能形成故障候选依据。</p>
          </article>

          <!-- 签收 -->
          <article class="te-panel side-panel evidence-panel" data-testid="evidence-panel">
            <h3>可签收热像依据</h3>

            <div v-if="evidence?.signature" class="sign-receipt" data-testid="sign-receipt">
              <div class="receipt-title">
                <span>✓ 已签收 {{ evidence.evidence_no }}</span>
                <span class="status-badge signed">{{ evidence.status }}</span>
              </div>
              <dl>
                <dt>签收人 / 时间</dt>
                <dd>{{ evidence.signature.signer }} ｜ {{ formatTime(evidence.signature.signed_at) }}</dd>
                <dt>签收范围</dt>
                <dd>
                  <span v-for="zid in evidence.signature.scope_zone_ids" :key="zid" class="scope-chip">{{ zoneShort(zid) }}</span>
                </dd>
                <dt>坐标帧</dt>
                <dd>{{ evidence.signature.coordinate_frame_id }}（签收时快照固化）</dd>
              </dl>
              <p class="receipt-statement">{{ evidence.signature.statement }}</p>
            </div>

            <div class="sign-scope">
              <label class="scope-label">签收范围（勾选须与模型实际影响温区一致）</label>
              <label
                v-for="zid in modelZoneIds"
                :key="zid"
                class="scope-check"
                :class="{ mismatch: !signScope.includes(zid) }"
                :data-testid="`scope-row-${zid}`"
              >
                <input
                  type="checkbox"
                  :checked="signScope.includes(zid)"
                  :data-testid="`sign-scope-${zid}`"
                  @change="toggleSignScope(zid)"
                />
                <span>{{ zoneShort(zid) }} · {{ zoneById(zid)?.max_temp ?? '—' }}℃</span>
                <em class="model-flag">模型入模</em>
              </label>
              <p class="scope-result" :class="scopeMatchesModel ? 'ok' : 'bad'" data-testid="scope-match">
                {{ scopeMatchesModel
                  ? '✓ 范围与模型入模温区一致，可以签收'
                  : `✗ 与模型入模范围不一致（模型：${modelZoneIds.map(zoneShort).join('、')}）` }}
              </p>
            </div>

            <label class="signer-field">
              <span>签收人</span>
              <input v-model="signer" data-testid="signer-input" placeholder="运维员姓名" />
            </label>

            <div class="evidence-actions">
              <button class="btn" type="button" data-testid="create-evidence" :disabled="creating" @click="createEvidence">
                {{ creating ? '生成中…' : '生成可签收依据' }}
              </button>
              <button
                class="btn primary"
                type="button"
                data-testid="sign-evidence"
                :disabled="signing || !evidence || evidence.status === '已签收' || evidence.status === '已退回'"
                @click="signCurrent"
              >
                {{ signing ? '签收中…' : evidence?.status === '已签收' ? '依据已签收' : '签收热像依据' }}
              </button>
            </div>

            <p v-if="actionError" class="te-alert error inline" role="alert" data-testid="evidence-error">{{ actionError }}</p>
            <p v-if="actionOk" class="te-alert ok inline" role="status" data-testid="evidence-ok">{{ actionOk }}</p>

            <RouterLink
              class="audit-link"
              to="/audit-review?app=AUD-APP-20261207-01"
              data-testid="goto-audit"
            >
              前往诊断审计，从审计打开已选温区复查 →
            </RouterLink>
          </article>
        </aside>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  thermalEvidenceApi,
  type BarItem,
  type ChartPoint,
  type Evidence,
  type SessionDetail,
  type SessionSummary,
  type ThermalZone,
} from '@/api/thermal-evidence'

const route = useRoute()
const router = useRouter()

const sessions = ref<SessionSummary[]>([])
const sessionId = ref<string>(String(route.query.session ?? 'INS-20261207-AM'))
const detail = ref<SessionDetail | null>(null)
const loading = ref(false)
const loadError = ref('')

const selectedZoneIds = ref<string[]>([])
const activeZoneId = ref<string>(String(route.query.zone ?? 'Z-NORTH'))
const layerVisible = ref<Record<string, boolean>>({})
const signScope = ref<string[]>([])
const signer = ref('周岭（运维员）')
const evidence = ref<Evidence | null>(null)

const creating = ref(false)
const signing = ref(false)
const actionError = ref('')
const actionOk = ref('')
const selectionSavedAt = ref('')

const W = computed(() => detail.value?.session.image_width ?? 640)
const H = computed(() => detail.value?.session.image_height ?? 480)
const gridX = computed(() => Array.from({ length: 7 }, (_, i) => Math.round((i * W.value) / 6)))
const gridY = computed(() => Array.from({ length: 5 }, (_, i) => Math.round((i * H.value) / 4)))

const activeCalName = computed(() => detail.value?.active_calibration?.map_name ?? '未标定（录入坐标）')
const zones = computed<ThermalZone[]>(() => detail.value?.zones ?? [])
const activeZone = computed<ThermalZone | null>(
  () => zones.value.find((z) => z.id === activeZoneId.value) ?? null,
)
const selectedZones = computed<ThermalZone[]>(() =>
  selectedZoneIds.value
    .map((id) => zones.value.find((z) => z.id === id))
    .filter((z): z is ThermalZone => Boolean(z)),
)
const modelRun = computed(() => detail.value?.model_run ?? null)
const modelZoneIds = computed<string[]>(() => modelRun.value?.input_zone_ids ?? [])
const activeCandidates = computed(() =>
  (modelRun.value?.candidates ?? []).filter((c) => c.related_zone_id === activeZoneId.value),
)

// 柱状图几何
const BAR_W = 560
const BAR_H = 240
const BAR_M = { t: 18, r: 18, b: 46, l: 42 }
const barItems = computed<BarItem[]>(() => {
  const layer = detail.value?.layers.find((l) => l.id === 'L-ANOMALY')
  return layer?.chart.kind === 'bar' ? layer.chart.items : []
})
const barTitle = computed(() => {
  const layer = detail.value?.layers.find((l) => l.id === 'L-ANOMALY')
  return layer?.chart.kind === 'bar' ? layer.chart.title : '各温区最高温（℃）'
})
const barThreshold = computed<number | null>(() => {
  const layer = detail.value?.layers.find((l) => l.id === 'L-ANOMALY')
  return layer?.chart.kind === 'bar' && typeof layer.chart.threshold === 'number' ? layer.chart.threshold : null
})
const barPlotW = BAR_W - BAR_M.l - BAR_M.r
const barPlotH = BAR_H - BAR_M.t - BAR_M.b
const barScaleMax = 110
function barX(i: number): number {
  const slot = barPlotW / Math.max(1, barItems.value.length)
  return BAR_M.l + slot * i + slot * 0.22
}
function barWidth(): number {
  return (barPlotW / Math.max(1, barItems.value.length)) * 0.56
}
function barY(v: number): number {
  return BAR_M.t + barPlotH - (v / barScaleMax) * barPlotH
}
function barHeight(v: number): number {
  return (v / barScaleMax) * barPlotH
}
function barColor(v: number): string {
  if (v >= 90) return '#dc2626'
  if (barThreshold.value !== null && v >= barThreshold.value) return '#ea580c'
  return '#175849'
}

// 曲线图几何
const LINE_W = 560
const LINE_H = 240
const LINE_M = { t: 18, r: 18, b: 40, l: 44 }
const profilePoints = computed<ChartPoint[]>(() => {
  const layer = detail.value?.layers.find((l) => l.id === 'L-THERM-GRID')
  return layer?.chart.kind === 'line' ? layer.chart.points : []
})
const profileTitle = computed(() => {
  const layer = detail.value?.layers.find((l) => l.id === 'L-THERM-GRID')
  return layer?.chart.kind === 'line' ? layer.chart.title : '红外温度图层采样曲线'
})
const lineDomain = computed<[number, number]>(() => {
  const layer = detail.value?.layers.find((l) => l.id === 'L-THERM-GRID')
  return layer?.chart.kind === 'line' ? layer.chart.domain : [30, 105]
})
const lineTicks = computed<number[]>(() => {
  const [lo, hi] = lineDomain.value
  const step = 20
  const ticks: number[] = []
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) ticks.push(v)
  return ticks
})
const linePlotW = LINE_W - LINE_M.l - LINE_M.r
const linePlotH = LINE_H - LINE_M.t - LINE_M.b
function lineX(x: number): number {
  return LINE_M.l + (x / 640) * linePlotW
}
function lineY(t: number): number {
  const [lo, hi] = lineDomain.value
  return LINE_M.t + linePlotH - ((t - lo) / (hi - lo)) * linePlotH
}
const linePath = computed(() =>
  profilePoints.value
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${lineX(p.x).toFixed(1)} ${lineY(p.t).toFixed(1)}`)
    .join(' '),
)
const areaPath = computed(() => {
  const pts = profilePoints.value
  if (!pts.length) return ''
  const first = pts[0]
  const last = pts[pts.length - 1]
  return `${linePath.value} L ${lineX(last.x).toFixed(1)} ${LINE_M.t + linePlotH} L ${lineX(first.x).toFixed(1)} ${LINE_M.t + linePlotH} Z`
})
const peak = computed<ChartPoint>(() =>
  profilePoints.value.reduce<ChartPoint>(
    (best, p) => (p.t > best.t ? p : best),
    profilePoints.value[0] ?? { x: 0, t: 0 },
  ),
)

const scopeMatchesModel = computed(() => {
  if (!modelZoneIds.value.length) return signScope.value.length > 0
  const a = [...signScope.value].sort().join('|')
  const b = [...modelZoneIds.value].sort().join('|')
  return a === b
})

function zoneById(id: string): ThermalZone | undefined {
  return zones.value.find((z) => z.id === id)
}
function zoneShort(id: string): string {
  return zoneById(id)?.short_name ?? id
}
function layerName(id: string): string {
  return detail.value?.layers.find((l) => l.id === id)?.name ?? id
}
function isSelected(id: string): boolean {
  return selectedZoneIds.value.includes(id)
}
function polygonPoints(z: ThermalZone): string {
  return z.geometry.polygon.map((p) => `${p[0]},${p[1]}`).join(' ')
}
function formatTime(s?: string | null): string {
  if (!s) return '—'
  return s.replace('T', ' ').slice(0, 16)
}
function tempClass(t: number): string {
  if (t >= 85) return 'temp-hot'
  if (t >= 78) return 'temp-warm'
  return 'temp-normal'
}
function levelClass(level: string): string {
  if (level === '严重异常') return 'lv-critical'
  if (level === '异常') return 'lv-abnormal'
  return 'lv-watch'
}

async function loadSessions(): Promise<void> {
  try {
    const result = await thermalEvidenceApi.listSessions()
    sessions.value = result.items
  } catch {
    // 批次下拉失败不阻塞当前详情
  }
}

async function load(): Promise<void> {
  loading.value = true
  loadError.value = ''
  actionError.value = ''
  actionOk.value = ''
  try {
    const d = await thermalEvidenceApi.sessionDetail(sessionId.value)
    detail.value = d
    evidence.value = d.evidence
    const visibility: Record<string, boolean> = {}
    for (const layer of d.layers) visibility[layer.id] = layer.default_visible
    layerVisible.value = visibility
    selectedZoneIds.value = d.selection?.zone_ids?.length
      ? [...d.selection.zone_ids]
      : d.model_run
        ? [...d.model_run.input_zone_ids]
        : []
    if (!activeZoneId.value || !d.zones.some((z) => z.id === activeZoneId.value)) {
      activeZoneId.value = d.zones.find((z) => z.anomaly)?.id ?? d.zones[0]?.id ?? ''
    }
    signScope.value = d.model_run ? [...d.model_run.input_zone_ids] : [...selectedZoneIds.value]
    selectionSavedAt.value = d.selection?.circled_at ? formatTime(d.selection.circled_at) : ''
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '热像数据加载失败'
  } finally {
    loading.value = false
  }
}

function onSessionChange(): void {
  activeZoneId.value = sessionId.value === 'INS-20261207-AM' ? 'Z-NORTH' : ''
  void router.replace({ query: { ...route.query, session: sessionId.value } })
  void load()
}

function toggleLayer(id: string): void {
  layerVisible.value = { ...layerVisible.value, [id]: !layerVisible.value[id] }
}

function openAnomalyLayer(): void {
  layerVisible.value = { ...layerVisible.value, 'L-ANOMALY': true }
  actionOk.value = '异常图层已打开：红色轮廓即热像病灶，可与右侧模型候选逐区核对'
  window.setTimeout(() => {
    if (actionOk.value.startsWith('异常图层已打开')) actionOk.value = ''
  }, 3200)
}

let saveSequence = 0
async function onZoneClick(z: ThermalZone): Promise<void> {
  activeZoneId.value = z.id
  const next = isSelected(z.id)
    ? selectedZoneIds.value.filter((id) => id !== z.id)
    : [...selectedZoneIds.value, z.id]
  selectedZoneIds.value = next
  const sequence = ++saveSequence
  try {
    const result = await thermalEvidenceApi.saveSelection(sessionId.value, next, signer.value)
    if (sequence === saveSequence && result.ok) {
      selectionSavedAt.value = formatTime(new Date().toISOString())
      actionOk.value = `圈选已保存：同次巡检 ${next.length} 个温区`
      window.setTimeout(() => {
        if (actionOk.value.startsWith('圈选已保存')) actionOk.value = ''
      }, 2600)
    }
  } catch (error) {
    actionError.value = error instanceof Error ? error.message : '圈选保存失败'
  }
}

function toggleSignScope(zid: string): void {
  signScope.value = signScope.value.includes(zid)
    ? signScope.value.filter((id) => id !== zid)
    : [...signScope.value, zid]
}

async function createEvidence(): Promise<void> {
  creating.value = true
  actionError.value = ''
  actionOk.value = ''
  try {
    const result = await thermalEvidenceApi.createEvidence(sessionId.value, signScope.value, signer.value)
    evidence.value = result.evidence
    actionOk.value = result.message
  } catch (error) {
    actionError.value = error instanceof Error ? error.message : '生成热像依据失败'
  } finally {
    creating.value = false
  }
}

async function signCurrent(): Promise<void> {
  if (!evidence.value) return
  signing.value = true
  actionError.value = ''
  actionOk.value = ''
  try {
    const result = await thermalEvidenceApi.signEvidence(
      evidence.value.id,
      signer.value,
      signScope.value,
    )
    evidence.value = result.evidence
    actionOk.value = result.message
  } catch (error) {
    actionError.value = error instanceof Error ? error.message : '签收失败'
  } finally {
    signing.value = false
  }
}

onMounted(() => {
  void loadSessions()
  void load()
})
</script>

<style scoped>
.te-view { display: flex; flex-direction: column; gap: 14px; }
.te-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
.te-head h2 { margin: 0 0 6px; }
.te-sub { margin: 0; color: var(--muted); font-size: 13px; max-width: 760px; line-height: 1.7; }
.te-head-actions { display: flex; gap: 10px; align-items: flex-end; flex-wrap: wrap; }
.session-pick { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); }
.session-pick select { min-width: 320px; padding: 8px 10px; border: 1px solid #9eafa4; border-radius: 6px; font: inherit; background: #fff; }
.te-rulebar { display: flex; flex-wrap: wrap; gap: 8px 22px; background: #e6ede7; border: 1px solid var(--border); border-radius: 10px; padding: 10px 14px; font-size: 13px; color: #344e40; }
.te-rulebar b { color: #163e32; }
.te-alert { border-radius: 8px; padding: 10px 14px; font-size: 13px; }
.te-alert.error { background: #fef3f2; border: 1px solid #fecdca; color: #b42318; }
.te-alert.warn { background: #fffbeb; border: 1px solid #fde68a; color: #92400e; }
.te-alert.ok { background: #ecfdf3; border: 1px solid #abefc6; color: #067647; }
.te-alert.inline { margin: 8px 0 0; }
.te-loading { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 28px; text-align: center; color: var(--muted); }

.te-layout { display: grid; grid-template-columns: minmax(0, 1fr) 380px; gap: 14px; align-items: start; }
.te-main { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.te-side { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.te-panel { background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 16px; box-shadow: 0 1px 2px rgb(16 42 32 / 4%); }
.te-panel-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 12px; flex-wrap: wrap; }
.te-panel h3 { margin: 0; font-size: 16px; color: #192e27; }
.te-meta { margin: 4px 0 0; font-size: 12px; color: var(--muted); line-height: 1.6; }
.te-hint { font-size: 12px; color: var(--muted); line-height: 1.6; margin: 8px 0 0; }

.layer-chips { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.layer-chip { display: inline-flex; align-items: center; gap: 7px; border: 1px solid var(--border); background: #f8faf8; border-radius: 999px; padding: 6px 12px; font-size: 12px; cursor: pointer; color: #344e40; }
.layer-chip em { font-style: normal; color: var(--muted); font-size: 11px; }
.layer-chip.on { background: #175849; border-color: #175849; color: #fff; }
.layer-chip.on em { color: #cfe6dc; }
.chip-dot { width: 9px; height: 9px; border-radius: 50%; background: #94a3b8; }
.chip-dot.kind-thermal_grid { background: #3b82f6; }
.chip-dot.kind-anomaly { background: #ef4444; }
.chip-dot.kind-zone_stats { background: #f59e0b; }

.map-frame { border: 1px solid #22303f; border-radius: 10px; overflow: hidden; background: #0a1020; }
.thermal-svg { display: block; width: 100%; height: auto; }
.zone-polygon { cursor: pointer; transition: fill-opacity 0.15s, stroke-width 0.15s; }
.zone-polygon:hover { fill-opacity: 0.42; }
.zone-polygon.active { filter: drop-shadow(0 0 6px rgb(253 224 71 / 80%)); }
.zone-hit { cursor: pointer; }
.map-legend { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; padding: 8px 12px; background: #0f1a2c; color: #cbd5e1; font-size: 12px; }
.lg-dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; }
.map-tip { color: #94a3b8; margin-left: auto; }

.chart-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.chart-card { margin: 0; border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px 6px; background: #fbfdfb; min-width: 0; }
.chart-card figcaption { font-size: 13px; font-weight: 700; color: #344e40; margin-bottom: 4px; }
.chart-svg { width: 100%; height: auto; display: block; }
.chart-axis-text { font-size: 11px; fill: #50665e; }
.chart-threshold-text { font-size: 11px; fill: #b42318; }
.bar-value-text { font-size: 12px; font-weight: 700; fill: #192e27; }
.bar-label-text { font-size: 12px; fill: #344e40; }
.bar-rect { transition: opacity 0.15s; }
.bar-rect:hover { opacity: 0.82; }
.peak-text { font-size: 12px; font-weight: 700; fill: #b91c1c; }

.zone-table { margin-top: 12px; }
.zone-table tr.active td { background: #eef5f0; }
.temp-hot { color: #dc2626; }
.temp-warm { color: #ea580c; }
.temp-normal { color: #175849; }
.rise-cell { font-family: 'IBM Plex Mono', monospace; }
.level-tag { display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 12px; }
.lv-critical { background: #fee2e2; color: #b91c1c; }
.lv-abnormal { background: #ffedd5; color: #c2410c; }
.lv-watch { background: #fef9c3; color: #a16207; }

.zone-pick-list { list-style: none; margin: 10px 0 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.zone-pick { width: 100%; display: flex; align-items: center; gap: 10px; border: 1px solid var(--border); background: #f8faf8; border-radius: 8px; padding: 9px 10px; cursor: pointer; font: inherit; font-size: 13px; text-align: left; }
.zone-pick.active { border-color: #ab6e29; box-shadow: 0 0 0 1px #ab6e29 inset; }
.zone-pick.picked { background: #eef5f0; border-color: #708c70; }
.pick-check { width: 20px; height: 20px; border-radius: 5px; border: 1.5px solid #9eafa4; display: inline-grid; place-items: center; color: #fff; font-size: 13px; flex: none; }
.zone-pick.picked .pick-check { background: #175849; border-color: #175849; }
.pick-name { flex: 1; min-width: 0; }
.pick-temp { font-family: 'IBM Plex Mono', monospace; font-weight: 700; color: #b91c1c; }

.model-meta { font-size: 12px; color: var(--muted); margin: 8px 0; line-height: 1.7; }
.active-zone-line { font-size: 13px; margin: 8px 0 10px; padding: 8px 10px; background: #f4f7f4; border-radius: 8px; }
.candidate-card { border: 1px solid var(--border); border-left: 4px solid #175849; border-radius: 8px; padding: 10px 12px; margin-bottom: 10px; background: #fbfdfb; }
.candidate-card[data-fault='轴承故障'] { border-left-color: #dc2626; }
.cand-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.cand-rank { font-family: 'IBM Plex Mono', monospace; color: var(--muted); font-size: 12px; }
.cand-head strong { font-size: 14px; }
.fault-tag { font-size: 11px; padding: 2px 8px; border-radius: 999px; }
.fault-tag.bearing { background: #fee2e2; color: #b91c1c; }
.fault-tag.other { background: #ffedd5; color: #c2410c; }
.cand-score { margin-left: auto; font-family: 'IBM Plex Mono', monospace; font-weight: 700; color: #175849; }
.cand-metrics { font-size: 12px; color: #344e40; margin: 6px 0; }
.cand-metrics .up { color: #dc2626; }
.cand-reason { margin: 0; font-size: 12.5px; line-height: 1.7; color: #42574e; }
.model-input { margin-top: 6px; font-size: 12px; color: var(--muted); }
.model-input summary { cursor: pointer; color: #175849; font-weight: 600; }
.model-input p { margin: 6px 0; line-height: 1.7; }
.scope-line { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.scope-chip { display: inline-block; background: #e6ede7; color: #163e32; border-radius: 999px; padding: 2px 10px; font-size: 12px; margin: 2px 0; }
.scope-chip.model { background: #dce9cc; }

.sign-receipt { border: 1px solid #abefc6; background: #ecfdf3; border-radius: 10px; padding: 12px; margin-bottom: 12px; }
.receipt-title { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-weight: 700; color: #067647; font-size: 13px; }
.status-badge { font-size: 11px; padding: 2px 9px; border-radius: 999px; }
.status-badge.signed { background: #067647; color: #fff; }
.sign-receipt dl { display: grid; grid-template-columns: 88px 1fr; gap: 4px 8px; margin: 8px 0; font-size: 12px; }
.sign-receipt dt { color: #50665e; }
.sign-receipt dd { margin: 0; }
.receipt-statement { margin: 6px 0 0; font-size: 12px; line-height: 1.7; color: #344e40; }

.sign-scope { display: flex; flex-direction: column; gap: 6px; margin-bottom: 10px; }
.scope-label { font-size: 12px; color: var(--muted); }
.scope-check { display: flex; align-items: center; gap: 8px; border: 1px solid var(--border); border-radius: 8px; padding: 7px 10px; font-size: 13px; cursor: pointer; background: #fbfdfb; }
.scope-check.mismatch { border-color: #fecdca; background: #fef3f2; }
.scope-check input { accent-color: #175849; }
.model-flag { margin-left: auto; font-style: normal; font-size: 11px; color: #175849; background: #dce9cc; border-radius: 999px; padding: 1px 8px; }
.scope-result { margin: 2px 0 0; font-size: 12px; }
.scope-result.ok { color: #067647; }
.scope-result.bad { color: #b42318; }
.signer-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--muted); margin-bottom: 10px; }
.signer-field input { padding: 8px 10px; border: 1px solid #9eafa4; border-radius: 6px; font: inherit; }
.evidence-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.audit-link { display: inline-block; margin-top: 12px; font-size: 13px; font-weight: 600; }

@media (max-width: 1180px) {
  .te-layout { grid-template-columns: 1fr; }
  .chart-grid { grid-template-columns: 1fr; }
}
@media (max-width: 720px) {
  .session-pick select { min-width: 0; width: 100%; }
  .te-head-actions { width: 100%; }
  .te-head-actions .session-pick { flex: 1; }
}
</style>
