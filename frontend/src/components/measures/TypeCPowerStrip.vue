<script setup lang="ts">
import { computed } from 'vue'
import type { HibikeLocale, PowerProfile } from '@/types/telemetry'
import { HIBIKE_MESSAGES } from '@/i18n/locales'
import { formatVolts, formatWatts } from '@/utils/formatters'

interface Props {
  power: PowerProfile | null
  locale: HibikeLocale
}

const props = defineProps<Props>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].cpu.powerStrip)

const hasVin = computed(
  () => props.power?.vin_v != null && Number.isFinite(props.power.vin_v),
)

const isDroop = computed(() => props.power?.voltage_health === 'droop_warn')

const formattedVin = computed(() => formatVolts(props.power?.vin_v, 2))

const sourceText = computed(() => {
  const src = props.power?.source_kind ?? 'unknown'
  const rail = props.power?.rail_nominal_v ?? 5
  if (src === 'adapter_hv') return t.value.sourceAdapterHv(rail)
  if (src === 'adapter_5v') return t.value.sourceAdapter5v
  return t.value.sourceUsbHost5v
})

const minVoltText = computed(() => {
  const minV = props.power?.vin_min_v ?? props.power?.vin_v
  return t.value.minVolt(formatVolts(minV, 2))
})

const estPowerText = computed(() => {
  const w = props.power?.est_power_w
  if (w == null || !Number.isFinite(w)) return null
  return t.value.estPower(formatWatts(w, 1))
})

const stripClasses = computed(() => ({
  'typec-power-strip': true,
  'strip-droop': isDroop.value,
}))
</script>

<template>
  <div v-if="hasVin" :class="stripClasses">
    <div class="strip-row-primary">
      <div class="vin-reading-group">
        <span :class="['vin-dot', isDroop ? 'vin-dot-warn' : 'vin-dot-ok']"></span>
        <span class="vin-label">{{ t.vinLabel }}</span>
        <strong class="vin-hero tabular-nums">{{ formattedVin }}</strong>
      </div>

      <span :class="['vin-health-pill', isDroop ? 'health-warn' : 'health-ok']">
        {{ isDroop ? t.healthDroop : t.healthOk }}
      </span>
    </div>

    <div class="strip-row-meta tabular-nums">
      <span class="power-source-tag">{{ sourceText }}</span>
      <span class="meta-sep">·</span>
      <span class="vin-meta-text">{{ minVoltText }}</span>
      <template v-if="estPowerText">
        <span class="meta-sep">·</span>
        <span class="vin-meta-text">{{ estPowerText }}</span>
      </template>
    </div>
  </div>
</template>

<style scoped>
.typec-power-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 14px;
  margin-bottom: 14px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-brass);
}

.strip-droop {
  border-color: var(--amber-rosin-stroke);
}

.strip-row-primary {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  flex-shrink: 0;
}

.vin-reading-group {
  display: flex;
  align-items: center;
  gap: 7px;
}

.vin-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.vin-dot-ok {
  background: var(--uji-matcha-stroke);
  box-shadow: 0 0 0 3px var(--uji-matcha-soft);
}

.vin-dot-warn {
  background: var(--amber-rosin-stroke);
  box-shadow: 0 0 0 3px var(--amber-rosin-soft);
}

.vin-label {
  font-size: 0.86rem;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.vin-hero {
  font-size: 1.08rem;
  font-weight: 800;
  color: var(--ink-primary);
  white-space: nowrap;
}

.vin-health-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: var(--radius-pill);
  font-size: 0.83rem;
  font-weight: 700;
  white-space: nowrap;
}

.health-ok {
  background: var(--uji-matcha-soft);
  color: var(--uji-matcha);
}

.health-warn {
  background: var(--amber-rosin-soft);
  color: var(--amber-rosin);
}

.strip-row-meta {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
  white-space: nowrap;
}

.power-source-tag {
  font-size: 0.85rem;
  font-weight: 700;
  color: var(--brass-ink);
  white-space: nowrap;
}

.meta-sep {
  opacity: 0.45;
  color: var(--ink-secondary);
}

.vin-meta-text {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
}

@media (max-width: 767px) {
  .typec-power-strip {
    flex-direction: column;
    align-items: stretch;
    gap: 7px;
    padding: 9px 12px;
  }

  .strip-row-primary {
    justify-content: space-between;
  }

  .strip-row-meta {
    padding-top: 6px;
    border-top: 1px dashed var(--border-subtle);
    gap: 6px;
  }
}
</style>
