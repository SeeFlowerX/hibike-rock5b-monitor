<script setup lang="ts">
import { computed } from 'vue'
import type { HibikeLocale, MemoryMetrics } from '@/types/telemetry'
import { HIBIKE_MESSAGES } from '@/i18n/locales'
import { formatBytes, formatPct } from '@/utils/formatters'
import ScoreFrameCard from '@/components/layout/ScoreFrameCard.vue'

interface Props {
  memory: MemoryMetrics | null
  locale: HibikeLocale
}

const props = defineProps<Props>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].memory)

const chordSegments = computed(() => {
  const total = Math.max(1, props.memory?.total_bytes ?? 1)
  const usedPct = Math.min(100, Math.max(0, ((props.memory?.used_bytes ?? 0) / total) * 100))
  const bufShmBytes = (props.memory?.buffers_bytes ?? 0) + (props.memory?.shmem_bytes ?? 0)
  const bufPct = Math.min(100 - usedPct, Math.max(0, (bufShmBytes / total) * 100))
  const cacheRawPct = ((props.memory?.cached_bytes ?? 0) / total) * 100
  const cachePct = Math.min(100 - usedPct - bufPct, Math.max(0, cacheRawPct))
  return {
    usedPct: Number(usedPct.toFixed(1)),
    bufPct: Number(bufPct.toFixed(1)),
    cachePct: Number(cachePct.toFixed(1)),
  }
})

const zramList = computed(() => props.memory?.zram ?? [])

function formatShortZramBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0B'
  if (bytes >= 1024 ** 3) return `${(bytes / 1024 ** 3).toFixed(1)}G`
  if (bytes >= 1024 ** 2) return `${(bytes / 1024 ** 2).toFixed(1)}M`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(0)}K`
  return `${Math.round(bytes)}B`
}
</script>

<template>
  <ScoreFrameCard
    measure-no="04"
    :title="t.title"
    accent="ribbon"
  >
    <template #actions>
      <span class="ddr-chip tabular-nums">
        {{ memory?.ddr_clock_mhz ? `${memory.ddr_clock_mhz} MHz` : '2112 MHz' }}
      </span>
    </template>

    <!-- Clean Single-Language Memory Pair -->
    <div class="mem-hero-pair">
      <div class="hero-stat-box">
        <div class="stat-top-line">
          <span class="stat-label">{{ t.appUsed }}</span>
          <span class="stat-meta tabular-nums">{{ formatBytes(memory?.used_bytes, 1) }}</span>
        </div>
        <strong class="stat-big tabular-nums">{{ formatPct(memory?.usage_pct) }}</strong>
      </div>

      <div class="hero-stat-box">
        <div class="stat-top-line">
          <span class="stat-label">{{ t.pageCache }}</span>
          <span class="stat-meta tabular-nums">
            {{ t.availPrefix }} {{ formatBytes(memory?.available_bytes, 1) }}
          </span>
        </div>
        <strong class="stat-big tone-cool tabular-nums">
          {{ formatBytes(memory?.cached_bytes, 1) }}
        </strong>
      </div>
    </div>

    <!-- Chord Allocation Bar + Single-Line Legend -->
    <div class="chord-well">
      <div class="chord-bar-track" role="img" aria-label="Memory Allocation Breakdown">
        <div
          class="chord-seg seg-used"
          :style="{ width: `${chordSegments.usedPct}%` }"
        ></div>
        <div
          class="chord-seg seg-buf"
          :style="{ width: `${chordSegments.bufPct}%` }"
        ></div>
        <div
          class="chord-seg seg-cache"
          :style="{ width: `${chordSegments.cachePct}%` }"
        ></div>
      </div>

      <div class="chord-legend tabular-nums">
        <span class="legend-item">
          <i class="swatch seg-used"></i>{{ t.legendApp }} {{ formatBytes(memory?.used_bytes, 1) }}
        </span>
        <span class="legend-item">
          <i class="swatch seg-cache"></i>{{ t.legendCache }} {{ formatBytes(memory?.cached_bytes, 1) }}
        </span>
        <span class="legend-item">
          <i class="swatch seg-free"></i>{{ t.legendSwap }} {{ formatBytes(memory?.swap_used_bytes, 0) }}
        </span>
      </div>
    </div>

    <!-- Crisp Strictly Single-Line ZRAM Rows -->
    <div class="zram-stack">
      <div v-for="z in zramList" :key="z.name" class="zram-line tabular-nums">
        <div class="zram-id">
          <strong>{{ z.name }}</strong>
          <span class="zram-role">{{ z.mount_or_role }}</span>
          <span class="zram-algo">· {{ z.algo }}</span>
        </div>
        <div class="zram-stats">
          <span class="zram-bytes-full">
            {{ formatBytes(z.orig_data_bytes, 1) }} → {{ formatBytes(z.compr_data_bytes, 1) }}
          </span>
          <span class="zram-bytes-short">
            {{ formatShortZramBytes(z.orig_data_bytes) }} → {{ formatShortZramBytes(z.compr_data_bytes) }}
          </span>
          <strong class="zram-ratio">{{ z.ratio.toFixed(1) }}×</strong>
        </div>
      </div>
    </div>
  </ScoreFrameCard>
</template>

<style scoped>
.ddr-chip {
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  background: var(--ribbon-blue-soft);
  color: var(--ribbon-blue);
  font-size: 0.8125rem;
  font-weight: 700;
  white-space: nowrap;
}

.mem-hero-pair {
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

.stat-meta {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--ink-caption);
}

.stat-big {
  font-size: 1.62rem;
  font-weight: 800;
  line-height: 1.12;
  color: var(--ink-primary);
}

.chord-well {
  padding: 12px 13px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  margin-bottom: 12px;
}

.chord-bar-track {
  display: flex;
  width: 100%;
  height: 11px;
  border-radius: var(--radius-pill);
  background: var(--bg-card);
  border: 1px solid var(--border-subtle);
  overflow: hidden;
  margin-bottom: 9px;
}

.chord-seg {
  height: 100%;
  transition: width 0.38s ease;
}

.seg-used {
  background: var(--brass-gold);
}

.seg-buf {
  background: var(--euphonium-copper);
}

.seg-cache {
  background: var(--ribbon-blue-stroke);
  opacity: 0.72;
}

.seg-free {
  background: var(--border-card);
}

.chord-legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 14px;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--ink-secondary);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.swatch {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 3px;
}

.zram-stack {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: auto;
}

.zram-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: nowrap;
  gap: 8px;
  padding: 10px 13px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  font-size: 0.84rem;
}

.zram-id {
  display: flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
  min-width: 0;
}

.zram-id strong {
  color: var(--ink-primary);
}

.zram-role,
.zram-algo {
  color: var(--ink-secondary);
  font-weight: 600;
}

.zram-stats {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.zram-bytes-short {
  display: none;
}

.zram-ratio {
  color: var(--uji-matcha);
  font-weight: 800;
}

@media (max-width: 520px) {
  .stat-meta,
  .zram-algo,
  .zram-bytes-full {
    display: none;
  }

  .zram-bytes-short {
    display: inline;
  }

  .zram-line {
    padding: 9px 11px;
    font-size: 0.82rem;
  }
}
</style>
