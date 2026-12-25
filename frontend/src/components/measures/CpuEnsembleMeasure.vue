<script setup lang="ts">
import { computed } from 'vue'
import type {
  CpuCore,
  CpuMetrics,
  HibikeLocale,
  PowerProfile,
  SystemIdentity,
} from '@/types/telemetry'
import { HIBIKE_MESSAGES } from '@/i18n/locales'
import { formatPct, formatTemp, formatVolts } from '@/utils/formatters'
import ScoreFrameCard from '@/components/layout/ScoreFrameCard.vue'
import MusicalClefIcon from '@/components/svg/MusicalClefIcon.vue'
import TypeCPowerStrip from '@/components/measures/TypeCPowerStrip.vue'

interface Props {
  cpu: CpuMetrics | null
  power: PowerProfile | null
  system: SystemIdentity | null
  locale: HibikeLocale
}

const props = defineProps<Props>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].cpu)

const a55Cores = computed<CpuCore[]>(() => {
  const list = props.cpu?.cores.filter((c) => c.id < 4) ?? []
  if (list.length > 0) return list
  return [0, 1, 2, 3].map((id) => ({
    id,
    part: '2nd_a55',
    arch: 'Cortex-A55',
    cluster: 'little',
    chair_no: id + 1,
    online: true,
    usage_pct: 0,
    cur_mhz: 1200,
    scaling_max_mhz: 1200,
    hw_max_mhz: 1800,
    governor: 'schedutil',
    temp_c: null,
  }))
})

const a76Cores = computed<CpuCore[]>(() => {
  const list = props.cpu?.cores.filter((c) => c.id >= 4) ?? []
  if (list.length > 0) return list
  return [4, 5, 6, 7].map((id) => ({
    id,
    part: '1st_a76',
    arch: 'Cortex-A76',
    cluster: id < 6 ? 'big0' : 'big2',
    chair_no: id + 1,
    online: false,
    usage_pct: null,
    cur_mhz: null,
    scaling_max_mhz: null,
    hw_max_mhz: 2400,
    governor: 'offline',
    temp_c: null,
  }))
})

const onlineA76Count = computed(() => a76Cores.value.filter((c) => c.online).length)
const isQuartet = computed(
  () => props.power?.profile !== 'full_octet' && onlineA76Count.value === 0,
)
const isVoltageDroop = computed(() => props.power?.voltage_health === 'droop_warn')

const formationBadgeText = computed(() => {
  const base = isQuartet.value ? t.value.quartetBadge : t.value.octetBadge
  if (props.power?.vin_v != null && Number.isFinite(props.power.vin_v)) {
    const rail = props.power.rail_nominal_v ?? (isQuartet.value ? 5 : 20)
    const modePrefix =
      props.power.source_kind === 'adapter_hv'
        ? `${rail}V PD`
        : props.power.source_kind === 'adapter_5v'
          ? '5V DC'
          : '5V C2C'
    return `${modePrefix} · ${formatVolts(props.power.vin_v, 2)}`
  }
  return base
})

const loadAvgFormatted = computed(() => {
  const la = props.system?.loadavg
  if (!la) return '-- / -- / --'
  return `${la[0].toFixed(2)} / ${la[1].toFixed(2)} / ${la[2].toFixed(2)}`
})

const loadAvgMobileFormatted = computed(() => {
  const la = props.system?.loadavg
  if (!la) return '--/--/--'
  return `${la[0].toFixed(2)}/${la[1].toFixed(2)}/${la[2].toFixed(2)}`
})

// Shared cluster metadata printed ONCE on section header instead of 4x inside every core card!
const a55ClusterHeaderMeta = computed(() => {
  const c0 = a55Cores.value[0]
  const gov = c0?.governor ?? 'schedutil'
  const cap = c0?.scaling_max_mhz ?? props.power?.max_freq_cap_mhz ?? 1800
  const temp = c0?.temp_c != null ? ` · ${formatTemp(c0.temp_c, 0)}` : ''
  return `${gov} · ≤${cap} MHz${temp}`
})

const a76ClusterHeaderMeta = computed(() => {
  const c4 = a76Cores.value.find((c) => c.online) ?? a76Cores.value[0]
  const gov = c4?.governor ?? 'schedutil'
  const cap = c4?.scaling_max_mhz ?? c4?.hw_max_mhz ?? 2400
  const temp = c4?.temp_c != null ? ` · ${formatTemp(c4.temp_c, 0)}` : ''
  return `${gov} · ≤${cap} MHz${temp}`
})
</script>

<template>
  <ScoreFrameCard
    measure-no="02"
    :title="t.title"
    accent="brass"
  >
    <template #actions>
      <span
        :class="[
          'formation-pill',
          'tabular-nums',
          isVoltageDroop
            ? 'formation-droop'
            : isQuartet
              ? 'formation-quartet'
              : 'formation-octet',
        ]"
      >
        {{ formationBadgeText }}
      </span>
    </template>

    <!-- Single-Language Clean Top Summary Row -->
    <div class="ensemble-summary-bar">
      <div class="summary-primary">
        <span class="summary-caption">{{ t.totalCpu }}</span>
        <strong class="summary-hero tabular-nums">{{ formatPct(cpu?.usage_pct) }}</strong>
      </div>

      <div class="summary-metric">
        <span class="summary-caption">{{ t.loadAvg }}</span>
        <strong class="summary-val summary-load-desktop tabular-nums">{{ loadAvgFormatted }}</strong>
        <strong class="summary-val summary-load-mobile tabular-nums">{{ loadAvgMobileFormatted }}</strong>
      </div>

      <div class="summary-metric">
        <span class="summary-caption">{{ t.threads }}</span>
        <strong class="summary-val tabular-nums">
          {{ system?.procs_running ?? 0 }} / {{ system?.procs_total ?? 0 }}
          <span class="cores-sub">({{ t.coresActive(cpu?.online_cores ?? 4, 8) }})</span>
        </strong>
      </div>
    </div>

    <!-- Hardware SARADC_IN6 Type-C VIN & Auto-Detected Power Rail Telemetry -->
    <TypeCPowerStrip :power="power" :locale="locale" />

    <!-- 2nd Part: Active Cortex-A55 x 4 (Clean 2-line Core Cards!) -->
    <div class="concert-section">
      <div class="section-header-strip">
        <div class="section-title-left">
          <MusicalClefIcon kind="bass" :size="17" class="section-clef" />
          <span class="section-part-title serif-score">{{ t.part2Title }}</span>
        </div>
        <span class="section-meta tabular-nums">{{ a55ClusterHeaderMeta }}</span>
      </div>

      <div class="chairs-grid">
        <article
          v-for="core in a55Cores"
          :key="core.id"
          class="chair-card chair-online"
        >
          <div class="chair-top-line tabular-nums">
            <span class="core-id">CPU{{ core.id }}</span>
            <strong class="chair-usage">{{ formatPct(core.usage_pct) }}</strong>
          </div>

          <div class="soundbar-track">
            <div
              class="soundbar-fill soundbar-a55"
              :style="{ width: `${Math.min(100, Math.max(2, core.usage_pct ?? 0))}%` }"
            ></div>
          </div>

          <div class="chair-mhz tabular-nums">
            {{ core.cur_mhz ?? '--' }} MHz
          </div>
        </article>
      </div>
    </div>

    <!-- 1st Part: Cortex-A76 x 4 — Sleek Single-Row Tacet Rest Strip when Offline in 5V C2C! -->
    <div class="concert-section a76-section">
      <div v-if="onlineA76Count === 0" class="tacet-single-strip">
        <div class="tacet-strip-left">
          <MusicalClefIcon kind="treble" :size="15" class="section-clef" />
          <span class="section-part-title serif-score">{{ t.tacetStripLabel }}</span>
        </div>

        <div class="tacet-strip-right">
          <MusicalClefIcon kind="tacet" :size="16" class="tacet-rest-icon" />
          <span class="dynamic-glyph tacet-word">Tacet</span>
          <span class="tacet-note tabular-nums">{{ t.tacetStripNote(2400) }}</span>
        </div>
      </div>

      <!-- Expands to 4 Soloist Cards Automatically When Any A76 Core Comes Online -->
      <template v-else>
        <div class="section-header-strip">
          <div class="section-title-left">
            <MusicalClefIcon kind="treble" :size="15" class="section-clef" />
            <span class="section-part-title serif-score">{{ t.part1Title }}</span>
          </div>
          <span class="section-meta tabular-nums">{{ a76ClusterHeaderMeta }}</span>
        </div>

        <div class="chairs-grid">
          <article
            v-for="core in a76Cores"
            :key="core.id"
            :class="['chair-card', core.online ? 'chair-online chair-a76' : 'chair-offline-mini']"
          >
            <div class="chair-top-line tabular-nums">
              <span class="core-id">CPU{{ core.id }}</span>
              <strong v-if="core.online" class="chair-usage">{{ formatPct(core.usage_pct) }}</strong>
              <span v-else class="dynamic-glyph tacet-word">Tacet</span>
            </div>

            <div class="soundbar-track">
              <div
                class="soundbar-fill soundbar-a76"
                :style="{ width: `${core.online ? Math.min(100, Math.max(2, core.usage_pct ?? 0)) : 0}%` }"
              ></div>
            </div>

            <div class="chair-mhz tabular-nums">
              {{ core.online && core.cur_mhz != null ? `${core.cur_mhz} MHz` : `Max ${core.hw_max_mhz} MHz` }}
            </div>
          </article>
        </div>
      </template>
    </div>
  </ScoreFrameCard>
</template>

<style scoped>
.formation-pill {
  display: inline-flex;
  align-items: center;
  padding: 4px 11px;
  border-radius: var(--radius-pill);
  font-size: 0.82rem;
  font-weight: 700;
  white-space: nowrap;
}

.formation-quartet {
  background: var(--uji-matcha-soft);
  color: var(--uji-matcha);
}

.formation-octet {
  background: var(--brass-gold-soft);
  color: var(--brass-ink);
}

.formation-droop {
  background: var(--amber-rosin-soft);
  color: var(--amber-rosin);
}

.ensemble-summary-bar {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  align-items: center;
  gap: 10px 18px;
  padding: 12px 15px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  margin-bottom: 14px;
}

.summary-primary,
.summary-metric {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.summary-caption {
  font-size: 0.83rem;
  font-weight: 600;
  color: var(--ink-secondary);
}

.summary-hero {
  font-size: 1.68rem;
  font-weight: 800;
  line-height: 1.12;
  color: var(--ink-primary);
}

.summary-val {
  font-size: 1.04rem;
  font-weight: 700;
  color: var(--ink-primary);
}

.summary-load-mobile {
  display: none;
}

.cores-sub {
  font-size: 0.83rem;
  font-weight: 600;
  color: var(--ink-secondary);
}

.concert-section + .concert-section {
  margin-top: 14px;
}

.a76-section {
  margin-top: auto;
  padding-top: 14px;
}

.section-header-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 9px;
}

.section-title-left {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.section-clef {
  color: var(--brass-ink);
}

.section-part-title {
  font-size: 0.94rem;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
}

.section-meta {
  font-size: 0.83rem;
  font-weight: 600;
  color: var(--ink-secondary);
}

.chairs-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.chair-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
  padding: 12px 13px;
  border-radius: 11px;
}

.chair-online {
  background: var(--bg-well);
  border: 1px solid var(--border-card);
}

.chair-a76 {
  border-color: var(--border-brass);
}

.chair-offline-mini {
  background: var(--bg-canvas);
  border: 1px dashed var(--border-brass);
  opacity: 0.88;
}

.chair-top-line {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
}

.core-id {
  font-size: 0.85rem;
  font-weight: 700;
  color: var(--ink-secondary);
}

.chair-usage {
  font-size: 1.32rem;
  font-weight: 800;
  color: var(--ink-primary);
  line-height: 1.05;
}

.soundbar-track {
  width: 100%;
  height: 8px;
  border-radius: var(--radius-pill);
  background: var(--bg-card);
  border: 1px solid var(--border-subtle);
  overflow: hidden;
}

.soundbar-fill {
  height: 100%;
  border-radius: var(--radius-pill);
  transition: width 0.38s ease;
}

.soundbar-a55 {
  background: linear-gradient(90deg, var(--uji-matcha-stroke), var(--brass-gold));
}

.soundbar-a76 {
  background: linear-gradient(90deg, var(--brass-gold), var(--euphonium-copper));
}

.chair-mhz {
  font-size: 0.84rem;
  font-weight: 700;
  color: var(--ink-secondary);
}

/* Sleek Single-Row Offline Tacet Rest Strip */
.tacet-single-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 14px;
  padding: 11px 14px;
  border-radius: 11px;
  background: var(--bg-canvas);
  border: 1px dashed var(--border-brass);
}

.tacet-strip-left,
.tacet-strip-right {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.tacet-rest-icon {
  color: var(--brass-ink);
}

.tacet-word {
  font-size: 1.05rem;
  color: var(--brass-ink);
}

.tacet-note {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
}

@media (max-width: 767px) {
  .summary-load-desktop {
    display: none;
  }

  .summary-load-mobile {
    display: inline;
  }

  .ensemble-summary-bar {
    grid-template-columns: minmax(0, 1fr);
    gap: 7px;
    padding: 10px 12px;
    overflow: hidden;
  }

  .summary-primary,
  .summary-metric {
    flex-direction: row;
    align-items: baseline;
    justify-content: space-between;
    gap: 6px;
  }

  .summary-metric {
    padding-top: 6px;
    border-top: 1px dashed var(--border-subtle);
  }

  .summary-caption,
  .summary-val {
    white-space: nowrap;
  }

  .summary-hero {
    font-size: 1.32rem;
  }

  .summary-val {
    font-size: 0.9rem;
  }

  .chairs-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 9px;
  }

  .tacet-single-strip {
    flex-direction: column;
    align-items: flex-start;
    gap: 6px;
    padding: 10px 12px;
  }

  .section-part-title {
    font-size: 0.88rem;
  }

  .tacet-note {
    font-size: 0.82rem;
  }
}
</style>
