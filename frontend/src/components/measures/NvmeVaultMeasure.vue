<script setup lang="ts">
import { computed } from 'vue'
import type { HibikeLocale, StorageMetrics } from '@/types/telemetry'
import { HIBIKE_MESSAGES } from '@/i18n/locales'
import {
  formatBytes,
  formatDecimalStorage,
  formatPct,
  formatRate,
} from '@/utils/formatters'
import ScoreFrameCard from '@/components/layout/ScoreFrameCard.vue'

interface Props {
  storage: StorageMetrics | null
  locale: HibikeLocale
}

const props = defineProps<Props>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].nvme)

const rootFs = computed(() => {
  return (
    props.storage?.filesystems.find((fs) => fs.mount === '/') ??
    props.storage?.filesystems[0] ??
    null
  )
})

const smart0eStatus = computed(() => {
  const smart = props.storage?.smart
  const m = t.value
  if (!smart) {
    return { text: m.smartLoading, cls: 'smart-watch' }
  }
  if (smart.media_errors_delta > 0 || smart.critical_warning > 0 || !smart.healthy) {
    return { text: m.smartAlert(smart.media_errors, smart.media_errors_delta), cls: 'smart-alert' }
  }
  if (smart.media_errors > 0) {
    return { text: m.smartWatch(smart.media_errors), cls: 'smart-watch' }
  }
  return { text: m.smartClean, cls: 'smart-clean' }
})
</script>

<template>
  <ScoreFrameCard
    measure-no="05"
    :title="t.title"
    accent="matcha"
  >
    <template #actions>
      <span :class="['smart-pill', 'tabular-nums', smart0eStatus.cls]">
        {{ smart0eStatus.text }}
      </span>
    </template>

    <!-- Clean Live Read / Write Pair (No cluttered IOPS sub-lines!) -->
    <div class="io-hero-pair">
      <div class="hero-stat-box">
        <span class="stat-label">{{ t.liveRead }}</span>
        <strong class="stat-big tabular-nums">{{ formatRate(storage?.io.read_bps) }}</strong>
      </div>

      <div class="hero-stat-box">
        <span class="stat-label">{{ t.liveWrite }}</span>
        <strong class="stat-big tone-warm tabular-nums">{{ formatRate(storage?.io.write_bps) }}</strong>
      </div>
    </div>

    <!-- 3 Crisp Single-Line Ledger Rows -->
    <div class="boot-ledger-well tabular-nums">
      <div class="ledger-row">
        <span class="ledger-key">{{ t.bootRwKey }}</span>
        <strong class="ledger-val">
          {{
            t.bootRwVal(
              formatBytes(storage?.io.boot_read_bytes, 1),
              formatBytes(storage?.io.boot_write_bytes, 1),
            )
          }}
        </strong>
      </div>

      <div class="ledger-row">
        <span class="ledger-key">{{ t.lifetimeKey }}</span>
        <strong class="ledger-val">
          TBW {{ formatDecimalStorage(storage?.smart.data_written_bytes, 1) }} · TBR
          {{ formatDecimalStorage(storage?.smart.data_read_bytes, 1) }}
        </strong>
      </div>

      <div class="ledger-row">
        <span class="ledger-key">{{ t.healthKey }}</span>
        <strong class="ledger-val">
          {{
            t.healthVal(
              storage?.smart.avail_spare_pct ?? 100,
              storage?.smart.percent_used ?? 2,
              (storage?.smart.power_on_hours ?? 0).toLocaleString(),
            )
          }}
        </strong>
      </div>
    </div>

    <!-- Rootfs Capacity Footer -->
    <div class="rootfs-meter">
      <div class="rootfs-labels tabular-nums">
        <span>{{ t.rootfsLabel(rootFs?.mount ?? '/', formatDecimalStorage(rootFs?.avail_bytes, 0)) }}</span>
        <strong>
          {{ formatDecimalStorage(rootFs?.used_bytes, 1) }} /
          {{ formatDecimalStorage(rootFs?.total_bytes, 0) }} ({{ formatPct(rootFs?.use_pct) }})
        </strong>
      </div>
      <div class="unified-progress-track">
        <div
          class="unified-progress-fill"
          :style="{ width: `${Math.min(100, Math.max(2, rootFs?.use_pct ?? 0))}%` }"
        ></div>
      </div>
    </div>
  </ScoreFrameCard>
</template>

<style scoped>
.smart-pill {
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  font-size: 0.8125rem;
  font-weight: 700;
  white-space: nowrap;
}

.smart-clean {
  background: var(--uji-matcha-soft);
  color: var(--uji-matcha);
}

.smart-watch {
  background: var(--brass-gold-soft);
  color: var(--brass-ink);
  border: 1px solid var(--border-brass);
}

.smart-alert {
  background: var(--sakura-crimson-soft);
  color: var(--sakura-crimson);
}

.io-hero-pair {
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
}

.stat-label {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--ink-secondary);
}

.stat-big {
  font-size: 1.54rem;
  font-weight: 800;
  line-height: 1.15;
  color: var(--ink-primary);
}

.boot-ledger-well {
  display: flex;
  flex-direction: column;
  gap: 9px;
  padding: 12px 13px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  margin-bottom: 12px;
}

.ledger-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 4px 10px;
  font-size: 0.84rem;
}

.ledger-key {
  color: var(--ink-secondary);
  font-weight: 600;
}

.ledger-val {
  color: var(--ink-primary);
  font-weight: 700;
}

.rootfs-meter {
  margin-top: auto;
}

.rootfs-labels {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 4px 10px;
  font-size: 0.83rem;
  font-weight: 600;
  color: var(--ink-secondary);
  margin-bottom: 6px;
}

.rootfs-labels strong {
  color: var(--ink-primary);
}

.unified-progress-track {
  width: 100%;
  height: 9px;
  border-radius: var(--radius-pill);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  overflow: hidden;
}

.unified-progress-fill {
  height: 100%;
  border-radius: var(--radius-pill);
  background: linear-gradient(90deg, var(--uji-matcha-stroke), var(--brass-gold));
  transition: width 0.35s ease;
}
</style>
