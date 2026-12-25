<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import type { HibikeLocale, HistoryRange, HistoryResponse } from '@/types/telemetry'
import { HIBIKE_MESSAGES } from '@/i18n/locales'
import { formatCompactAxisRate, formatRate } from '@/utils/formatters'
import ScoreFrameCard from '@/components/layout/ScoreFrameCard.vue'
import MusicalStaffChart, { type StaffSeriesConfig } from '@/components/measures/MusicalStaffChart.vue'

interface Props {
  history: HistoryResponse | null
  selectedRange: HistoryRange
  locale: HibikeLocale
  loading?: boolean
}

interface Emits {
  changeRange: [range: HistoryRange]
  refreshHistory: []
}

const props = withDefaults(defineProps<Props>(), {
  loading: false,
})

const emit = defineEmits<Emits>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].history)

const expandedChart = shallowRef<'load' | 'thermal' | 'flow' | null>(null)

const rangeOptions = computed<Array<{ value: HistoryRange; label: string }>>(() => [
  { value: '5m', label: t.value.ranges.r5m },
  { value: '15m', label: t.value.ranges.r15m },
  { value: '1h', label: t.value.ranges.r1h },
  { value: '6h', label: t.value.ranges.r6h },
  { value: '24h', label: t.value.ranges.r24h },
  { value: '72h', label: t.value.ranges.r72h },
])

const points = computed(() => props.history?.points ?? [])
const startTs = computed(() => props.history?.start_ts ?? 0)
const endTs = computed(() => props.history?.end_ts ?? 0)
const gapSec = computed(() => props.history?.gap_threshold_sec ?? 15)

const loadSeries = computed<StaffSeriesConfig[]>(() => {
  const pts = points.value
  const s = t.value.series
  return [
    {
      key: 'cpu',
      label: s.cpu,
      color: 'var(--brass-gold)',
      fillMode: 'soft',
      defaultActive: true,
      values: pts.map((p) => ({ ts: p.ts, value: p.cpu_pct })),
    },
    {
      key: 'gpu',
      label: s.gpu,
      color: 'var(--euphonium-copper)',
      fillMode: 'none',
      defaultActive: true,
      values: pts.map((p) => ({ ts: p.ts, value: p.gpu_pct })),
    },
    {
      key: 'mem',
      label: s.mem,
      color: 'var(--ribbon-blue-stroke)',
      fillMode: 'none',
      defaultActive: true,
      values: pts.map((p) => ({ ts: p.ts, value: p.mem_pct })),
    },
    {
      key: 'npu',
      label: s.npu,
      color: 'var(--uji-matcha-stroke)',
      fillMode: 'none',
      defaultActive: false,
      values: pts.map((p) => ({ ts: p.ts, value: p.npu_pct })),
    },
  ]
})

const thermalSeries = computed<StaffSeriesConfig[]>(() => {
  const pts = points.value
  const s = t.value.series
  return [
    {
      key: 'eff',
      label: s.eff,
      color: 'var(--euphonium-copper)',
      fillMode: 'thermal-waterfall',
      defaultActive: true,
      values: pts.map((p) => ({ ts: p.ts, value: p.eff_temp_c })),
    },
    {
      key: 'nvme',
      label: s.nvme,
      color: 'var(--amber-rosin-stroke)',
      fillMode: 'none',
      defaultActive: true,
      values: pts.map((p) => ({ ts: p.ts, value: p.nvme_temp_c })),
    },
    {
      key: 'soc',
      label: s.soc,
      color: 'var(--uji-matcha-stroke)',
      fillMode: 'none',
      defaultActive: true,
      values: pts.map((p) => ({ ts: p.ts, value: p.soc_temp_c })),
    },
    {
      key: 'gpu_t',
      label: s.gpuT,
      color: 'var(--brass-gold)',
      fillMode: 'none',
      defaultActive: false,
      values: pts.map((p) => ({ ts: p.ts, value: p.gpu_temp_c })),
    },
    {
      key: 'npu_t',
      label: s.npuT,
      color: 'var(--ribbon-blue-stroke)',
      fillMode: 'none',
      defaultActive: false,
      values: pts.map((p) => ({ ts: p.ts, value: p.npu_temp_c })),
    },
  ]
})

const flowSeries = computed<StaffSeriesConfig[]>(() => {
  const pts = points.value
  const s = t.value.series
  return [
    {
      key: 'net_rx',
      label: s.netRx,
      color: 'var(--ribbon-blue-stroke)',
      fillMode: 'soft',
      defaultActive: true,
      values: pts.map((p) => ({ ts: p.ts, value: p.net_rx_bps })),
    },
    {
      key: 'net_tx',
      label: s.netTx,
      color: 'var(--uji-matcha-stroke)',
      fillMode: 'none',
      defaultActive: true,
      values: pts.map((p) => ({ ts: p.ts, value: p.net_tx_bps })),
    },
    {
      key: 'disk_w',
      label: s.diskW,
      color: 'var(--euphonium-copper)',
      fillMode: 'none',
      defaultActive: true,
      values: pts.map((p) => ({ ts: p.ts, value: p.disk_write_bps })),
    },
    {
      key: 'disk_r',
      label: s.diskR,
      color: 'var(--brass-gold)',
      fillMode: 'none',
      defaultActive: false,
      values: pts.map((p) => ({ ts: p.ts, value: p.disk_read_bps })),
    },
  ]
})

function toggleExpand(target: 'load' | 'thermal' | 'flow'): void {
  expandedChart.value = expandedChart.value === target ? null : target
}

const fmtPct = (v: number) => `${v.toFixed(0)}%`
const fmtDeg = (v: number) => `${v.toFixed(1)}°C`
const fmtDegAxis = (v: number) => `${v.toFixed(0)}°C`
const fmtFlow = (v: number) => formatRate(v)
const fmtFlowAxis = (v: number) => formatCompactAxisRate(v)
</script>

<template>
  <ScoreFrameCard
    measure-no="06"
    :title="t.title"
  >
    <template #actions>
      <div class="desktop-history-bar">
        <div class="range-strip" role="group" aria-label="History Range">
          <button
            v-for="opt in rangeOptions"
            :key="opt.value"
            type="button"
            :class="['range-pill', 'tabular-nums', { 'range-pill-active': selectedRange === opt.value }]"
            @click="emit('changeRange', opt.value)"
          >
            {{ opt.label }}
          </button>
        </div>
      </div>

      <button
        type="button"
        class="reload-history-btn tabular-nums"
        :disabled="loading"
        @click="emit('refreshHistory')"
      >
        {{ loading ? t.loadingBtn : t.pointsBtn(history?.count ?? 0) }}
      </button>
    </template>

    <!-- Mobile Swipeable Range Strip (Keeps card header strictly 1 single line on 360px mobile!) -->
    <div class="mobile-range-row pill-scroll-strip" role="group" aria-label="History Range">
      <button
        v-for="opt in rangeOptions"
        :key="`m-${opt.value}`"
        type="button"
        :class="['range-pill', 'tabular-nums', { 'range-pill-active': selectedRange === opt.value }]"
        @click="emit('changeRange', opt.value)"
      >
        {{ opt.label }}
      </button>
    </div>

    <div class="staves-trio-grid">
      <div :class="['staff-col', { 'staff-col-expanded': expandedChart === 'load' }]">
        <MusicalStaffChart
          chart-id="load"
          :title="t.staff1Title"
          clef="treble"
          :range="selectedRange"
          :locale="locale"
          :start-ts="startTs"
          :end-ts="endTs"
          :gap-threshold-sec="gapSec"
          :series="loadSeries"
          :fixed-min="0"
          :fixed-max="100"
          :unit-formatter="fmtPct"
          :expanded="expandedChart === 'load'"
          @toggle-expand="toggleExpand('load')"
        />
      </div>

      <div :class="['staff-col', { 'staff-col-expanded': expandedChart === 'thermal' }]">
        <MusicalStaffChart
          chart-id="thermal"
          :title="t.staff2Title"
          clef="treble"
          :range="selectedRange"
          :locale="locale"
          :start-ts="startTs"
          :end-ts="endTs"
          :gap-threshold-sec="gapSec"
          :series="thermalSeries"
          :fixed-min="25"
          :soft-max-floor="68"
          :unit-formatter="fmtDeg"
          :axis-formatter="fmtDegAxis"
          :expanded="expandedChart === 'thermal'"
          @toggle-expand="toggleExpand('thermal')"
        />
      </div>

      <div :class="['staff-col', { 'staff-col-expanded': expandedChart === 'flow' }]">
        <MusicalStaffChart
          chart-id="flow"
          :title="t.staff3Title"
          clef="bass"
          :range="selectedRange"
          :locale="locale"
          :start-ts="startTs"
          :end-ts="endTs"
          :gap-threshold-sec="gapSec"
          :series="flowSeries"
          :fixed-min="0"
          :soft-max-floor="1048576"
          :unit-formatter="fmtFlow"
          :pill-formatter="fmtFlowAxis"
          :axis-formatter="fmtFlowAxis"
          :expanded="expandedChart === 'flow'"
          @toggle-expand="toggleExpand('flow')"
        />
      </div>
    </div>
  </ScoreFrameCard>
</template>

<style scoped>
.desktop-history-bar {
  display: flex;
  align-items: center;
}

.mobile-range-row {
  display: none;
}

.range-strip {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 3px 4px;
  border-radius: var(--radius-pill);
  background: var(--bg-well);
  border: 1px solid var(--border-card);
}

.range-pill {
  min-height: 32px;
  padding: 5px 12px;
  border: 1px solid transparent;
  border-radius: var(--radius-pill);
  background: transparent;
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
  transition:
    background-color 0.16s ease,
    color 0.16s ease,
    border-color 0.16s ease;
}

.range-pill:hover {
  color: var(--ink-primary);
}

.range-pill-active {
  background: var(--pill-active-bg);
  border-color: var(--pill-active-border);
  color: var(--pill-active-ink);
}

.range-pill-active:hover {
  color: var(--pill-active-ink);
}

.reload-history-btn {
  min-height: 34px;
  padding: 5px 12px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--border-card);
  background: var(--bg-well);
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.reload-history-btn:hover:not(:disabled) {
  border-color: var(--brass-gold);
  color: var(--ink-primary);
}

.staves-trio-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 13px;
}

.staff-col {
  min-width: 0;
}

.staff-col-expanded {
  grid-column: 1 / -1;
}

@media (max-width: 1180px) {
  .staves-trio-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 860px) {
  .desktop-history-bar {
    display: none;
  }

  .mobile-range-row {
    display: flex;
    padding: 3px 4px;
    margin-bottom: 11px;
    border-radius: var(--radius-pill);
    background: var(--bg-well);
    border: 1px solid var(--border-card);
  }

  .range-pill {
    min-height: 38px;
    padding: 6px 13px;
    font-size: 0.84rem;
  }

  .reload-history-btn {
    min-height: 36px;
  }
}
</style>
