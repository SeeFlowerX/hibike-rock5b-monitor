<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import type { HibikeLocale, ProcessEntry, ProcessesMetrics } from '@/types/telemetry'
import { HIBIKE_MESSAGES } from '@/i18n/locales'
import ScoreFrameCard from '@/components/layout/ScoreFrameCard.vue'

interface Props {
  processes: ProcessesMetrics | null
  locale: HibikeLocale
}

const props = defineProps<Props>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].processes)

const sortMode = shallowRef<'cpu' | 'mem'>('cpu')

const activeList = computed<ProcessEntry[]>(() => {
  const src = sortMode.value === 'cpu' ? props.processes?.top_cpu : props.processes?.top_mem
  return (src ?? []).slice(0, 7)
})

function barPercent(proc: ProcessEntry): number {
  if (sortMode.value === 'cpu') {
    return Math.min(100, Math.max(2, proc.cpu_norm_pct || proc.cpu_pct / 4))
  }
  return Math.min(100, Math.max(2, proc.mem_pct * 3))
}
</script>

<template>
  <ScoreFrameCard
    measure-no="08"
    :title="t.title"
    accent="brass"
  >
    <template #actions>
      <div class="proc-mode-pills" role="group" aria-label="Process Sort">
        <button
          type="button"
          :class="['proc-tab', { 'proc-tab-active': sortMode === 'cpu' }]"
          @click="sortMode = 'cpu'"
        >
          {{ t.tabCpu }}
        </button>
        <button
          type="button"
          :class="['proc-tab', { 'proc-tab-active': sortMode === 'mem' }]"
          @click="sortMode = 'mem'"
        >
          {{ t.tabMem }}
        </button>
      </div>
    </template>

    <!-- Crisp Single-Line Process Rows (>= 13.5px, zero 2-line clutter!) -->
    <div class="proc-rows">
      <div
        v-for="(proc, idx) in activeList"
        :key="`${sortMode}-${proc.pid}`"
        class="proc-line tabular-nums"
        :title="`PID ${proc.pid} · ${proc.user} · ${proc.cmd}`"
      >
        <div
          class="proc-underlay-bar"
          :style="{ width: `${barPercent(proc)}%` }"
        ></div>

        <div class="proc-main">
          <span :class="['chair-rank', { 'rank-gold': idx === 0 }]">
            {{ idx + 1 }}
          </span>
          <strong class="proc-name">{{ proc.name }}</strong>
        </div>

        <span class="proc-cpu">{{ proc.cpu_norm_pct.toFixed(1) }}%</span>
        <span class="proc-mem">
          {{ proc.rss_mb >= 100 ? proc.rss_mb.toFixed(0) : proc.rss_mb.toFixed(1) }}M
        </span>
      </div>

      <div v-if="activeList.length === 0" class="proc-empty">
        {{ t.loading }}
      </div>
    </div>
  </ScoreFrameCard>
</template>

<style scoped>
.proc-mode-pills {
  display: inline-flex;
  padding: 2px;
  border-radius: var(--radius-pill);
  background: var(--bg-well);
  border: 1px solid var(--border-card);
}

.proc-tab {
  min-height: 30px;
  padding: 4px 11px;
  border: 1px solid transparent;
  border-radius: var(--radius-pill);
  background: transparent;
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.proc-tab-active {
  background: var(--pill-active-bg);
  border-color: var(--pill-active-border);
  color: var(--pill-active-ink);
}

.proc-rows {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 8px;
  flex: 1;
}

.proc-line {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 52px 58px;
  align-items: center;
  gap: 7px;
  padding: 10px 11px;
  border-radius: 9px;
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  overflow: hidden;
  font-size: 0.85rem;
}

.proc-underlay-bar {
  position: absolute;
  inset: 0 auto 0 0;
  background: var(--brass-gold-soft);
  pointer-events: none;
  transition: width 0.35s ease;
}

.proc-main,
.proc-cpu,
.proc-mem {
  position: relative;
  z-index: 1;
}

.proc-main {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}

.chair-rank {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--bg-card);
  border: 1px solid var(--border-card);
  font-size: 0.8125rem;
  font-weight: 800;
  color: var(--ink-secondary);
  flex-shrink: 0;
}

.rank-gold {
  background: var(--pill-active-bg);
  border-color: var(--pill-active-border);
  color: var(--pill-active-ink);
}

.proc-name {
  color: var(--ink-primary);
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.proc-cpu {
  text-align: right;
  font-weight: 700;
  color: var(--ink-primary);
}

.proc-mem {
  text-align: right;
  font-weight: 600;
  color: var(--ink-secondary);
}

.proc-empty {
  padding: 24px;
  text-align: center;
  font-size: 0.86rem;
  color: var(--ink-secondary);
}

@media (max-width: 767px) {
  .proc-tab {
    min-height: 36px;
    padding: 5px 12px;
    font-size: 0.83rem;
  }

  .proc-line {
    grid-template-columns: minmax(0, 1fr) 46px 50px;
    gap: 5px;
    padding: 9px 9px;
    font-size: 0.83rem;
  }

  .proc-main {
    gap: 6px;
  }

  .chair-rank {
    width: 20px;
    height: 20px;
  }
}
</style>
