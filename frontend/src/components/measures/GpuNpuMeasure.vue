<script setup lang="ts">
import { computed } from 'vue'
import type { GpuMetrics, HibikeLocale, NpuMetrics } from '@/types/telemetry'
import { HIBIKE_MESSAGES } from '@/i18n/locales'
import { classifyTempTone, formatPct, formatTemp } from '@/utils/formatters'
import ScoreFrameCard from '@/components/layout/ScoreFrameCard.vue'

interface Props {
  gpu: GpuMetrics | null
  npu: NpuMetrics | null
  locale: HibikeLocale
}

const props = defineProps<Props>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].gpuNpu)

const oppSteps = computed<number[]>(() => {
  const list = props.gpu?.available_mhz
  if (list && list.length > 0) {
    return [...list].sort((a, b) => a - b)
  }
  return [300, 400, 500, 600, 700, 800, 900, 1000]
})

const curGpuMhz = computed(() => props.gpu?.cur_mhz ?? 300)
const minGpuMhz = computed(() => oppSteps.value[0] ?? 300)
const maxGpuMhz = computed(() => oppSteps.value[oppSteps.value.length - 1] ?? 1000)
const gpuTone = computed(() => classifyTempTone(props.gpu?.temp_c, false))
const npuTone = computed(() => classifyTempTone(props.npu?.temp_c, false))
</script>

<template>
  <ScoreFrameCard
    measure-no="03"
    :title="t.title"
    accent="copper"
  >
    <template #actions>
      <span class="driver-chip tabular-nums">
        {{ gpu?.driver ?? 'panthor' }} · {{ npu?.driver ?? 'rocket' }}
      </span>
    </template>

    <!-- Equal-Weight Big GPU Load % & GPU Temp °C -->
    <div class="gpu-hero-pair">
      <div class="hero-stat-box">
        <div class="stat-top-line">
          <span class="stat-label">{{ t.gpuLoad }}</span>
          <span class="state-tag">
            {{ gpu?.runtime_status === 'active' ? t.stateActive : t.stateIdle }}
          </span>
        </div>
        <strong class="stat-big tabular-nums">{{ formatPct(gpu?.util_pct) }}</strong>
      </div>

      <div class="hero-stat-box">
        <div class="stat-top-line">
          <span class="stat-label">{{ t.gpuTemp }}</span>
          <span class="state-tag tabular-nums">{{ curGpuMhz }} MHz</span>
        </div>
        <strong :class="['stat-big', 'tabular-nums', `tone-${gpuTone}`]">
          {{ formatTemp(gpu?.temp_c) }}
        </strong>
      </div>
    </div>

    <!-- Clean 8-Step Brass Harmonic Ladder (No 8 cramped 9px numbers!) -->
    <div class="opp-ladder-well">
      <div class="opp-header">
        <span class="opp-caption">{{ t.oppTitle }}</span>
        <strong class="opp-current tabular-nums">
          {{ curGpuMhz }} / {{ maxGpuMhz }} MHz
        </strong>
      </div>

      <div class="opp-bars" role="list" aria-label="GPU Frequency Steps">
        <div
          v-for="(mhz, idx) in oppSteps"
          :key="mhz"
          role="listitem"
          :title="`${mhz} MHz`"
          :class="[
            'opp-step',
            {
              'opp-lit': mhz <= curGpuMhz,
              'opp-current-step': mhz === curGpuMhz,
            },
          ]"
        >
          <div class="opp-bar-track">
            <div
              class="opp-bar-column"
              :style="{ height: `${32 + ((idx + 1) / oppSteps.length) * 68}%` }"
            ></div>
          </div>
        </div>
      </div>

      <div class="opp-range-endpoints tabular-nums">
        <span>{{ minGpuMhz }} MHz</span>
        <span>{{ gpu?.governor ?? 'simple_ondemand' }}</span>
        <span>{{ maxGpuMhz }} MHz</span>
      </div>
    </div>

    <!-- Sleek Single-Block NPU Summary Row -->
    <div class="npu-strip">
      <span class="npu-name">{{ t.npuLabel }}</span>
      <div class="npu-metrics tabular-nums">
        <strong>{{ formatPct(npu?.util_pct) }}</strong>
        <span class="sep">·</span>
        <strong :class="`tone-${npuTone}`">{{ formatTemp(npu?.temp_c) }}</strong>
        <span class="sep">·</span>
        <span>{{ npu?.clock_mhz != null ? `${npu.clock_mhz} MHz` : 'SCMI' }}</span>
      </div>
    </div>
  </ScoreFrameCard>
</template>

<style scoped>
.driver-chip {
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  background: var(--euphonium-copper-soft);
  color: var(--euphonium-copper-ink);
  font-size: 0.8125rem;
  font-weight: 700;
  white-space: nowrap;
}

.gpu-hero-pair {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 12px;
}

.hero-stat-box {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 13px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  min-width: 0;
  overflow: hidden;
}

.stat-top-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  flex-wrap: nowrap;
  white-space: nowrap;
}

.stat-label {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--ink-secondary);
}

.state-tag {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--ink-caption);
}

.stat-big {
  font-size: 1.66rem;
  font-weight: 800;
  line-height: 1.12;
  color: var(--ink-primary);
}

.opp-ladder-well {
  padding: 11px 13px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  margin-bottom: 12px;
}

.opp-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 9px;
}

.opp-caption {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--ink-secondary);
}

.opp-current {
  font-size: 0.86rem;
  color: var(--brass-ink);
}

.opp-bars {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  gap: 6px;
  margin-bottom: 7px;
}

.opp-step {
  min-width: 0;
}

.opp-bar-track {
  width: 100%;
  height: 36px;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding: 3px;
  border-radius: 6px;
  background: var(--bg-card);
  border: 1px solid var(--border-subtle);
}

.opp-bar-column {
  width: 100%;
  border-radius: 3px;
  background: var(--border-card);
  transition: background-color 0.25s ease;
}

.opp-lit .opp-bar-column {
  background: var(--brass-gold);
}

.opp-current-step .opp-bar-track {
  border-color: var(--euphonium-copper);
}

.opp-current-step .opp-bar-column {
  background: linear-gradient(180deg, var(--euphonium-copper), var(--brass-gold));
}

.opp-range-endpoints {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--ink-secondary);
}

.npu-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 12px;
  margin-top: auto;
  padding: 11px 13px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
}

.npu-name {
  font-size: 0.86rem;
  font-weight: 700;
  color: var(--ink-primary);
}

.npu-metrics {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 0.86rem;
  color: var(--ink-secondary);
}

.npu-metrics strong {
  color: var(--ink-primary);
}

.sep {
  opacity: 0.45;
}
</style>
