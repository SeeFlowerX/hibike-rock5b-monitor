<script setup lang="ts">
import { computed, onMounted, onUnmounted, shallowRef, useTemplateRef } from 'vue'
import type { HibikeLocale } from '@/types/telemetry'
import { HIBIKE_MESSAGES } from '@/i18n/locales'
import {
  buildSegmentedPaths,
  detectFermataGaps,
  mapTsToX,
  type PlotBox,
} from '@/utils/staffPaths'
import { formatDateTimeFull, formatTimeAxis } from '@/utils/formatters'
import MusicalClefIcon from '@/components/svg/MusicalClefIcon.vue'

export interface StaffSeriesConfig {
  key: string
  label: string
  color: string
  fillMode?: 'none' | 'soft' | 'thermal-waterfall'
  defaultActive?: boolean
  values: Array<{ ts: number; value: number | null }>
}

interface Props {
  chartId: string
  title: string
  clef?: 'treble' | 'bass'
  range: string
  locale: HibikeLocale
  startTs: number
  endTs: number
  gapThresholdSec: number
  series: StaffSeriesConfig[]
  fixedMin?: number
  fixedMax?: number
  softMaxFloor?: number
  unitFormatter: (val: number) => string
  pillFormatter?: (val: number) => string
  axisFormatter?: (val: number) => string
  expanded?: boolean
}

interface Emits {
  toggleExpand: []
}

const props = withDefaults(defineProps<Props>(), {
  clef: 'treble',
  fixedMin: 0,
  fixedMax: undefined,
  softMaxFloor: 10,
  pillFormatter: undefined,
  axisFormatter: undefined,
  expanded: false,
})

const emit = defineEmits<Emits>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].history)

const wellRef = useTemplateRef<HTMLDivElement>('staffWell')
const svgRef = useTemplateRef<SVGSVGElement>('staffSvg')

const svgWidth = shallowRef(480)
const VIEW_H = 192

let resizeObserver: ResizeObserver | null = null

onMounted(() => {
  const el = wellRef.value
  if (!el) return
  const updateW = () => {
    const w = Math.round(el.clientWidth - 8)
    if (w >= 210) svgWidth.value = w
  }
  updateW()
  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(updateW)
    resizeObserver.observe(el)
  }
})

onUnmounted(() => {
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
})

const plotBox = computed<PlotBox>(() => ({
  left: svgWidth.value < 360 ? 70 : 84,
  right: Math.max(190, svgWidth.value - 12),
  top: 26,
  bottom: 152,
}))

const disabledKeys = shallowRef<Set<string>>(new Set())
const scrubIndex = shallowRef<number | null>(null)
const initializedDefaults = shallowRef(false)

const activeSeries = computed(() => {
  if (!initializedDefaults.value && props.series.length > 0) {
    const initialOff = new Set<string>()
    for (const s of props.series) {
      if (s.defaultActive === false) initialOff.add(s.key)
    }
    disabledKeys.value = initialOff
    initializedDefaults.value = true
  }
  const filtered = props.series.filter((s) => !disabledKeys.value.has(s.key))
  return filtered.length > 0 ? filtered : props.series.slice(0, 1)
})

function toggleSeries(key: string): void {
  const next = new Set(disabledKeys.value)
  if (next.has(key)) {
    next.delete(key)
  } else {
    const currentlyVisible = props.series.filter((s) => !next.has(s.key))
    if (currentlyVisible.length <= 1) return
    next.add(key)
  }
  disabledKeys.value = next
}

function isSeriesActive(key: string): boolean {
  return activeSeries.value.some((s) => s.key === key)
}

const allTimestamps = computed<number[]>(() => {
  const primary = props.series[0]?.values ?? []
  return primary.map((p) => p.ts)
})

const timeBounds = computed(() => {
  const tsList = allTimestamps.value
  const nowSec = Math.floor(Date.now() / 1000)
  const minT = props.startTs > 0 ? props.startTs : (tsList[0] ?? nowSec - 900)
  const maxT = props.endTs > minT ? props.endTs : Math.max(minT + 60, tsList[tsList.length - 1] ?? nowSec)
  return { minTs: minT, maxTs: maxT }
})

const yDomain = computed(() => {
  const minV = props.fixedMin ?? 0
  if (props.fixedMax != null) {
    return { minVal: minV, maxVal: props.fixedMax }
  }
  let peak = props.softMaxFloor ?? 10
  for (const s of activeSeries.value) {
    for (const pt of s.values) {
      if (pt.value != null && Number.isFinite(pt.value) && pt.value > peak) {
        peak = pt.value
      }
    }
  }
  const padded = peak * 1.12
  const niceMax = padded <= 10 ? Math.ceil(padded) : Math.ceil(padded / 4) * 4
  return { minVal: minV, maxVal: Math.max(minV + 4, niceMax) }
})

function formatAxisTick(val: number): string {
  return props.axisFormatter ? props.axisFormatter(val) : props.unitFormatter(val)
}

const staffLines = computed(() => {
  const box = plotBox.value
  const { minVal, maxVal } = yDomain.value
  const span = maxVal - minVal
  return [1, 0.75, 0.5, 0.25, 0].map((ratio, idx) => {
    const y = Number((box.bottom - ratio * (box.bottom - box.top)).toFixed(2))
    const val = minVal + ratio * span
    return {
      idx,
      y,
      label: idx % 2 === 0 ? formatAxisTick(val) : '',
    }
  })
})

const measureBars = computed(() => {
  const box = plotBox.value
  const width = box.right - box.left
  const count = width >= 760 ? 6 : width < 270 ? 3 : 4
  return Array.from({ length: count }, (_, i) => ({
    measureLabel: `M.0${i + 1}`,
    x: Number((box.left + (i / count) * width).toFixed(2)),
  }))
})

function formatResponsiveXTick(tsSec: number, plotWidth: number): string {
  if (plotWidth < 260 && (props.range === '24h' || props.range === '72h')) {
    const d = new Date(tsSec * 1000)
    const mo = String(d.getMonth() + 1).padStart(2, '0')
    const day = String(d.getDate()).padStart(2, '0')
    const hh = String(d.getHours()).padStart(2, '0')
    return `${mo}/${day} ${hh}h`
  }
  return formatTimeAxis(tsSec, props.range)
}

/**
 * Collision-proof X-axis timestamp ticks sized for crisp 13px monospace labels.
 */
const xTimeTicks = computed(() => {
  const box = plotBox.value
  const plotWidth = Math.max(100, box.right - box.left)
  const { minTs, maxTs } = timeBounds.value
  const sampleStr = formatResponsiveXTick(maxTs, plotWidth)
  const estLabelPx = Math.max(48, sampleStr.length * 8.4)

  let intervals = measureBars.value.length
  while (intervals > 1 && plotWidth / intervals - 1.5 * estLabelPx < 18) {
    intervals -= 1
  }

  return Array.from({ length: intervals + 1 }, (_, i) => {
    const ratio = i / intervals
    const x = Number((box.left + ratio * plotWidth).toFixed(2))
    const ts = Math.round(minTs + ratio * (maxTs - minTs))
    const anchor: 'start' | 'middle' | 'end' =
      i === 0 ? 'start' : i === intervals ? 'end' : 'middle'
    return {
      key: `xt-${i}`,
      x,
      anchor,
      label: formatResponsiveXTick(ts, plotWidth),
    }
  })
})

const renderedSeries = computed(() => {
  const box = plotBox.value
  const { minTs, maxTs } = timeBounds.value
  const { minVal, maxVal } = yDomain.value
  return activeSeries.value.map((s) =>
    ({
      ...s,
      ...buildSegmentedPaths(
        s.values,
        minTs,
        maxTs,
        minVal,
        maxVal,
        props.gapThresholdSec,
        box,
      ),
    }),
  )
})

const fermataGaps = computed(() =>
  detectFermataGaps(
    allTimestamps.value,
    timeBounds.value.minTs,
    timeBounds.value.maxTs,
    props.gapThresholdSec,
    plotBox.value,
  ),
)

const activePointIndex = computed<number | null>(() => {
  const len = allTimestamps.value.length
  if (len === 0) return null
  if (scrubIndex.value != null && scrubIndex.value >= 0 && scrubIndex.value < len) {
    return scrubIndex.value
  }
  return len - 1
})

const scrubPlayheadX = computed<number | null>(() => {
  if (scrubIndex.value == null) return null
  const ts = allTimestamps.value[scrubIndex.value]
  if (ts == null) return null
  return Number(
    mapTsToX(ts, timeBounds.value.minTs, timeBounds.value.maxTs, plotBox.value).toFixed(2),
  )
})

const headerTimeText = computed(() => {
  const m = t.value
  const idx = activePointIndex.value
  if (idx == null) return m.waitingSamples
  const ts = allTimestamps.value[idx] ?? 0
  if (scrubIndex.value != null) {
    return `♪ ${formatDateTimeFull(ts)}`
  }
  return `${m.latestPrefix} ${formatTimeAxis(ts, props.range)}`
})

function seriesCurrentText(s: StaffSeriesConfig): string {
  const idx = activePointIndex.value
  if (idx == null) return ''
  const val = s.values[idx]?.value
  if (val == null || !Number.isFinite(val)) return t.value.restWord
  const fmt = props.pillFormatter ?? props.unitFormatter
  return fmt(val)
}

function updateScrubFromClientX(clientX: number): void {
  const el = svgRef.value
  const tsList = allTimestamps.value
  const box = plotBox.value
  if (!el || tsList.length === 0) return
  const rect = el.getBoundingClientRect()
  if (rect.width <= 0) return
  const svgX = ((clientX - rect.left) / rect.width) * svgWidth.value
  const clampedRatio = Math.min(1, Math.max(0, (svgX - box.left) / (box.right - box.left)))
  const targetTs =
    timeBounds.value.minTs + clampedRatio * (timeBounds.value.maxTs - timeBounds.value.minTs)

  let lo = 0
  let hi = tsList.length - 1
  while (lo < hi) {
    const mid = (lo + hi) >> 1
    if ((tsList[mid] ?? 0) < targetTs) {
      lo = mid + 1
    } else {
      hi = mid
    }
  }
  if (lo > 0) {
    const prevDist = Math.abs((tsList[lo - 1] ?? 0) - targetTs)
    const currDist = Math.abs((tsList[lo] ?? 0) - targetTs)
    if (prevDist < currDist) lo = lo - 1
  }
  scrubIndex.value = lo
}

function onPointerMove(ev: PointerEvent): void {
  updateScrubFromClientX(ev.clientX)
}

function onTouchMove(ev: TouchEvent): void {
  const touch = ev.touches[0]
  if (touch) updateScrubFromClientX(touch.clientX)
}

function clearScrub(): void {
  scrubIndex.value = null
}
</script>

<template>
  <article class="staff-chart-card">
    <!-- Single-Line Staff Header: Clef + Title on Left, Timestamp + Zoom on Right -->
    <div class="staff-card-top">
      <div class="staff-heading">
        <MusicalClefIcon :kind="clef" :size="16" class="staff-clef-badge" />
        <h3 class="staff-title serif-score">{{ title }}</h3>
      </div>

      <div class="staff-top-right">
        <span :class="['readout-ts', 'tabular-nums', { 'readout-ts-active': scrubIndex != null }]">
          {{ headerTimeText }}
        </span>
        <span v-if="fermataGaps.length > 0" class="gap-pill tabular-nums">
          {{ t.gapCount(fermataGaps.length) }}
        </span>
        <button
          type="button"
          class="zoom-staff-btn"
          @click="emit('toggleExpand')"
        >
          {{ expanded ? t.collapseBtn : t.expandBtn }}
        </button>
      </div>
    </div>

    <!-- Unified Series Toggle Pills WITH Live/Scrubbed Value Inside (Zero duplicate rows!) -->
    <div class="series-toggle-strip pill-scroll-strip" role="group" aria-label="Series Toggle">
      <button
        v-for="s in series"
        :key="s.key"
        type="button"
        :class="['series-chip', 'tabular-nums', { 'series-chip-off': !isSeriesActive(s.key) }]"
        @click="toggleSeries(s.key)"
      >
        <span class="series-dot" :style="{ backgroundColor: s.color }"></span>
        <span>{{ s.label }}</span>
        <strong v-if="isSeriesActive(s.key) && seriesCurrentText(s)" class="series-live-val">
          {{ seriesCurrentText(s) }}
        </strong>
      </button>
    </div>

    <!-- 5-Line Musical Staff 1:1 Aspect-True SVG Score (>= 12.5px labels!) -->
    <div ref="staffWell" class="staff-svg-well">
      <svg
        ref="staffSvg"
        class="staff-svg"
        :viewBox="`0 0 ${svgWidth} ${VIEW_H}`"
        xmlns="http://www.w3.org/2000/svg"
        @pointermove="onPointerMove"
        @pointerleave="clearScrub"
        @touchstart.passive="onTouchMove"
        @touchmove.passive="onTouchMove"
        @touchend="clearScrub"
      >
        <defs>
          <linearGradient
            :id="`waterfall-${chartId}`"
            x1="0"
            :y1="plotBox.top"
            x2="0"
            :y2="plotBox.bottom"
            gradientUnits="userSpaceOnUse"
          >
            <stop offset="0%" stop-color="var(--sakura-crimson)" stop-opacity="0.46" />
            <stop offset="35%" stop-color="var(--amber-rosin-stroke)" stop-opacity="0.34" />
            <stop offset="68%" stop-color="var(--brass-gold)" stop-opacity="0.22" />
            <stop offset="100%" stop-color="var(--uji-matcha-stroke)" stop-opacity="0.06" />
          </linearGradient>

          <linearGradient
            v-for="s in renderedSeries"
            :id="`softfill-${chartId}-${s.key}`"
            :key="`grad-${s.key}`"
            x1="0"
            :y1="plotBox.top"
            x2="0"
            :y2="plotBox.bottom"
            gradientUnits="userSpaceOnUse"
          >
            <stop offset="0%" :stop-color="s.color" stop-opacity="0.28" />
            <stop offset="100%" :stop-color="s.color" stop-opacity="0.02" />
          </linearGradient>
        </defs>

        <!-- 5 Crisp Horizontal Musical Staff Lines & Left Y-Axis -->
        <g class="staff-horizontal-lines">
          <g v-for="line in staffLines" :key="line.idx">
            <line
              :x1="plotBox.left"
              :y1="line.y"
              :x2="plotBox.right"
              :y2="line.y"
              stroke="var(--staff-line)"
              :stroke-width="line.idx === 0 || line.idx === 4 ? 1.3 : 1.05"
            />
            <text
              v-if="line.label"
              :x="plotBox.left - 8"
              :y="line.y + 4"
              text-anchor="end"
              class="axis-y-text tabular-nums"
            >
              {{ line.label }}
            </text>
          </g>
        </g>

        <!-- Orchestral Left System Barline & Staff-Anchored Vector Clef Watermark -->
        <line
          :x1="plotBox.left"
          :y1="plotBox.top"
          :x2="plotBox.left"
          :y2="plotBox.bottom"
          stroke="var(--brass-gold)"
          stroke-opacity="0.72"
          stroke-width="1.8"
        />
        <g
          v-if="clef === 'treble'"
          :transform="`translate(${plotBox.left + 4}, ${plotBox.top + 22}) scale(2.15)`"
          class="staff-inline-clef"
        >
          <path
            d="M 13.5 31.5 C 13.5 33.8, 10.2 34.5, 8.8 32.8 C 7.8 31.6, 8.8 29.8, 10.4 30.2 C 11.4 30.5, 11.6 31.8, 10.6 32.3 M 13.5 31.5 L 11.8 5.2 C 11.6 2.5, 15.2 2.2, 16.2 5.2 C 17.2 8.2, 14.5 11.8, 10.2 15.2 C 5.8 18.6, 4.8 22.8, 7.6 25.8 C 10.4 28.8, 16.8 28.2, 18.4 23.8 C 19.8 19.8, 16.5 16.2, 12.6 17.2 C 9.5 18.0, 8.8 21.4, 11.2 23.2 C 12.6 24.2, 14.6 23.8, 15.2 22.4"
            stroke="var(--brass-gold)"
            stroke-opacity="0.24"
            stroke-width="1.6"
            fill="none"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </g>
        <g
          v-else
          :transform="`translate(${plotBox.left + 4}, ${plotBox.top + 28}) scale(2.2)`"
          class="staff-inline-clef"
        >
          <circle cx="7.5" cy="10.2" r="2.1" fill="var(--brass-gold)" fill-opacity="0.24" />
          <path
            d="M 7.5 10.2 C 6.2 5.5, 12.5 3.5, 15.6 6.8 C 18.6 10.0, 16.5 17.2, 6.8 23.2"
            stroke="var(--brass-gold)"
            stroke-opacity="0.24"
            stroke-width="1.8"
            fill="none"
            stroke-linecap="round"
          />
          <circle cx="20.2" cy="7.6" r="1.4" fill="var(--brass-gold)" fill-opacity="0.24" />
          <circle cx="20.2" cy="13.2" r="1.4" fill="var(--brass-gold)" fill-opacity="0.24" />
        </g>

        <!-- Vertical Measure Barlines (M.01 .. M.04/06) -->
        <g class="staff-measure-bars">
          <g v-for="m in measureBars" :key="m.measureLabel">
            <line
              v-if="m.measureLabel !== 'M.01'"
              :x1="m.x"
              :y1="plotBox.top"
              :x2="m.x"
              :y2="plotBox.bottom"
              stroke="var(--staff-barline)"
              stroke-width="1"
              stroke-dasharray="3 3"
            />
            <text :x="m.x + 4" :y="plotBox.top - 8" class="measure-top-text tabular-nums">
              {{ m.measureLabel }}
            </text>
          </g>

          <!-- Closing Orchestral Double Barline (||) -->
          <line
            :x1="plotBox.right - 3.5"
            :y1="plotBox.top"
            :x2="plotBox.right - 3.5"
            :y2="plotBox.bottom"
            stroke="var(--brass-gold)"
            stroke-opacity="0.7"
            stroke-width="1.15"
          />
          <line
            :x1="plotBox.right"
            :y1="plotBox.top"
            :x2="plotBox.right"
            :y2="plotBox.bottom"
            stroke="var(--brass-gold)"
            stroke-opacity="0.95"
            stroke-width="2.5"
          />

          <!-- Collision-Free >= 12.5px Bottom X-Axis Timestamps -->
          <text
            v-for="tk in xTimeTicks"
            :key="tk.key"
            :x="tk.x"
            :y="plotBox.bottom + 20"
            :text-anchor="tk.anchor"
            class="axis-x-text tabular-nums"
          >
            {{ tk.label }}
          </text>
        </g>

        <!-- Fermata Offline Rest Gap Shading -->
        <g v-for="(gap, gIdx) in fermataGaps" :key="`gap-${gIdx}`" class="fermata-gap-group">
          <rect
            :x="gap.x1"
            :y="plotBox.top"
            :width="Math.max(4, gap.x2 - gap.x1)"
            :height="plotBox.bottom - plotBox.top"
            fill="var(--bg-canvas)"
            fill-opacity="0.62"
          />
          <g
            v-if="gap.x2 - gap.x1 >= 18"
            :transform="`translate(${(gap.x1 + gap.x2) / 2}, ${(plotBox.top + plotBox.bottom) / 2})`"
          >
            <path
              d="M -7 2 C -5 -5, 5 -5, 7 2"
              stroke="var(--ink-caption)"
              stroke-width="1.5"
              fill="none"
              stroke-linecap="round"
            />
            <circle cx="0" cy="1" r="1.6" fill="var(--ink-caption)" />
          </g>
        </g>

        <!-- Area / Waterfall Fills -->
        <g v-for="s in renderedSeries" :key="`area-${s.key}`">
          <template v-if="s.fillMode && s.fillMode !== 'none'">
            <path
              v-for="(aPath, pIdx) in s.areaPaths"
              :key="`ap-${s.key}-${pIdx}`"
              :d="aPath"
              :fill="
                s.fillMode === 'thermal-waterfall'
                  ? `url(#waterfall-${chartId})`
                  : `url(#softfill-${chartId}-${s.key})`
              "
            />
          </template>
        </g>

        <!-- Crisp Segmented Note Curves -->
        <g v-for="s in renderedSeries" :key="`line-${s.key}`">
          <path
            v-for="(lPath, pIdx) in s.linePaths"
            :key="`lp-${s.key}-${pIdx}`"
            :d="lPath"
            fill="none"
            :stroke="s.color"
            stroke-width="2.2"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
          <ellipse
            v-if="s.lastPoint && scrubPlayheadX == null"
            :cx="s.lastPoint.x"
            :cy="s.lastPoint.y"
            rx="3.6"
            ry="2.6"
            :transform="`rotate(-20 ${s.lastPoint.x} ${s.lastPoint.y})`"
            :fill="s.color"
          />
        </g>

        <g v-if="allTimestamps.length === 0">
          <text
            :x="(plotBox.left + plotBox.right) / 2"
            :y="(plotBox.top + plotBox.bottom) / 2 + 4"
            text-anchor="middle"
            class="empty-staff-text"
          >
            {{ t.emptyStaffMsg }}
          </text>
        </g>

        <g v-if="scrubPlayheadX != null">
          <line
            :x1="scrubPlayheadX"
            :y1="plotBox.top - 4"
            :x2="scrubPlayheadX"
            :y2="plotBox.bottom + 2"
            stroke="var(--brass-gold)"
            stroke-width="1.8"
          />
        </g>
      </svg>
    </div>
  </article>
</template>

<style scoped>
.staff-chart-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 100%;
  padding: 12px 13px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
}

.staff-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 9px;
}

.staff-heading {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.staff-clef-badge {
  color: var(--brass-ink);
}

.staff-title {
  margin: 0;
  font-size: 0.96rem;
  font-weight: 800;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.staff-top-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.readout-ts {
  font-size: 0.8125rem;
  color: var(--ink-secondary);
  font-weight: 600;
  white-space: nowrap;
}

.readout-ts-active {
  color: var(--brass-ink);
  font-weight: 700;
}

.gap-pill {
  padding: 2px 8px;
  border-radius: var(--radius-pill);
  background: var(--amber-rosin-soft);
  color: var(--amber-rosin);
  font-size: 0.8125rem;
  font-weight: 700;
  white-space: nowrap;
}

.zoom-staff-btn {
  padding: 4px 10px;
  min-height: 30px;
  border-radius: 7px;
  border: 1px solid var(--border-card);
  background: var(--bg-card);
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.zoom-staff-btn:hover {
  border-color: var(--brass-gold);
  color: var(--ink-primary);
}

.series-toggle-strip {
  margin-bottom: 9px;
}

.series-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 33px;
  padding: 4px 9px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--border-brass);
  background: var(--bg-card);
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
  transition:
    background-color 0.16s ease,
    border-color 0.16s ease,
    color 0.16s ease;
}

.series-live-val {
  color: var(--ink-primary);
  font-weight: 800;
}

.series-chip-off {
  background: transparent;
  border: 1px dashed var(--border-card);
  color: var(--ink-secondary);
}

.series-chip-off .series-dot {
  opacity: 0.34;
}

.series-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.staff-svg-well {
  position: relative;
  width: 100%;
  background: var(--bg-card);
  border: 1px solid var(--border-card);
  border-radius: 9px;
  padding: 4px 4px 3px;
  overflow: hidden;
  touch-action: pan-y;
}

.staff-svg {
  display: block;
  width: 100%;
  height: 192px;
  cursor: crosshair;
}

.staff-inline-clef {
  pointer-events: none;
}

.axis-y-text {
  font-size: 13px;
  font-weight: 600;
  fill: var(--ink-secondary);
}

.axis-x-text {
  font-size: 13px;
  font-weight: 600;
  fill: var(--ink-secondary);
}

.measure-top-text {
  font-size: 13px;
  font-weight: 700;
  fill: var(--ink-caption);
}

@media (max-width: 767px) {
  .zoom-staff-btn {
    display: none;
  }
}

.empty-staff-text {
  font-size: 13.5px;
  font-weight: 600;
  fill: var(--ink-secondary);
}

@media (max-width: 767px) {
  .zoom-staff-btn {
    display: none;
  }

  .series-chip {
    min-height: 40px;
    padding: 6px 12px;
    font-size: 0.84rem;
  }
}
</style>
