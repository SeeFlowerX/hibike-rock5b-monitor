<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import type {
  FanControlRequest,
  FanMetrics,
  HibikeLocale,
  ThermalMetrics,
  ThermalZone,
} from '@/types/telemetry'
import {
  HIBIKE_MESSAGES,
  localizeDynamicCompact,
  localizeNvmeSensorName,
} from '@/i18n/locales'
import { classifyTempTone, formatPct, formatTemp } from '@/utils/formatters'
import ScoreFrameCard from '@/components/layout/ScoreFrameCard.vue'

interface Props {
  thermals: ThermalMetrics | null
  fan: FanMetrics | null
  locale: HibikeLocale
  fanBusy?: boolean
  fanError?: string | null
}

interface Emits {
  controlFan: [payload: FanControlRequest]
}

const props = withDefaults(defineProps<Props>(), {
  fanBusy: false,
  fanError: null,
})

const emit = defineEmits<Emits>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].tuner)

const showCustomPanel = shallowRef(false)
const showAllSensors = shallowRef(false)
const customDuty = shallowRef(55)
const customTtl = shallowRef(120)

const effTemp = computed(() => props.thermals?.effective_c ?? 0)
const socMax = computed(() => props.thermals?.soc_max_c ?? 0)
const nvmeMax = computed(() => props.thermals?.nvme_max_c ?? 0)
const nvmeEquiv = computed(() => props.thermals?.nvme_equiv_c ?? 0)

const governingDomain = computed(() => {
  if (!props.thermals) return t.value.domainWait
  return nvmeEquiv.value >= socMax.value ? t.value.domainNvme : t.value.domainSoc
})

const effTone = computed(() => classifyTempTone(effTemp.value, false))

const needleAngleDeg = computed(() => {
  const temp = Math.min(85, Math.max(25, effTemp.value || 45))
  if (temp <= 49) {
    return Number((((temp - 49) / (49 - 25)) * 80).toFixed(2))
  }
  return Number((((temp - 49) / (85 - 49)) * 80).toFixed(2))
})

const tunerTicks = Array.from({ length: 21 }, (_, idx) => {
  const deg = -80 + idx * 8
  const rad = ((deg - 90) * Math.PI) / 180
  const isMajor = idx % 5 === 0 || idx === 10
  const rOuter = 104
  const rInner = isMajor ? 94.5 : 98.5
  const cx = 122
  const cy = 112
  return {
    idx,
    isCenter: idx === 10,
    isMajor,
    x1: Number((cx + rInner * Math.cos(rad)).toFixed(2)),
    y1: Number((cy + rInner * Math.sin(rad)).toFixed(2)),
    x2: Number((cx + rOuter * Math.cos(rad)).toFixed(2)),
    y2: Number((cy + rOuter * Math.sin(rad)).toFixed(2)),
  }
})

const isInConcertPitch = computed(() => effTemp.value >= 34 && effTemp.value <= 59.5)

const fanDuty = computed(() => props.fan?.duty_pct ?? 0)
const isManualFan = computed(() => props.fan?.mode === 'manual')

const dynamicInfo = computed(() =>
  localizeDynamicCompact(props.fan?.dynamic_mark, fanDuty.value, props.locale),
)

const breathPresets = computed<
  Array<{ label: string; mark: string; mode: 'auto' | 'manual'; duty?: number }>
>(() => [
  { label: t.value.presetAuto, mark: '', mode: 'auto' },
  { label: '35%', mark: 'p', mode: 'manual', duty: 35 },
  { label: '55%', mark: 'mp', mode: 'manual', duty: 55 },
  { label: '75%', mark: 'f', mode: 'manual', duty: 75 },
  { label: '100%', mark: 'ff', mode: 'manual', duty: 100 },
])

const ttlOptions = computed(() => [
  { sec: 60, label: t.value.ttl1m },
  { sec: 120, label: t.value.ttl2m },
  { sec: 300, label: t.value.ttl5m },
])

function selectPreset(preset: { mode: 'auto' | 'manual'; duty?: number }): void {
  if (preset.mode === 'auto') {
    emit('controlFan', { mode: 'auto' })
  } else if (typeof preset.duty === 'number') {
    customDuty.value = preset.duty
    emit('controlFan', {
      mode: 'manual',
      duty_pct: preset.duty,
      ttl_sec: customTtl.value,
    })
  }
}

function submitCustomFan(): void {
  emit('controlFan', {
    mode: 'manual',
    duty_pct: Math.round(customDuty.value),
    ttl_sec: customTtl.value,
  })
}

function isPresetActive(preset: { mode: 'auto' | 'manual'; duty?: number }): boolean {
  if (preset.mode === 'auto') return !isManualFan.value
  if (!isManualFan.value || preset.duty == null) return false
  return Math.abs((props.fan?.target_duty_pct ?? fanDuty.value) - preset.duty) <= 3
}

function shortSocLabel(zone: ThermalZone): string {
  const zt = zone.type.toLowerCase()
  if (zt.includes('package')) return 'Package'
  if (zt.includes('bigcore0')) return 'Big0'
  if (zt.includes('bigcore2')) return 'Big2'
  if (zt.includes('little')) return 'Little'
  if (zt.includes('center')) return 'Center'
  if (zt.includes('gpu')) return 'GPU'
  if (zt.includes('npu')) return 'NPU'
  return zone.label
}

const nvmeCompositeC = computed(() => {
  const comp = props.thermals?.nvme_sensors.find((s) =>
    s.label.toLowerCase().includes('comp'),
  )
  return comp?.temp_c ?? props.thermals?.nvme_sensors[0]?.temp_c ?? null
})

const totalSensorCount = computed(() => {
  const soc = props.thermals?.soc_zones.length ?? 7
  const nvme = props.thermals?.nvme_sensors.length ?? 3
  const phy = props.thermals?.board_phy_c != null ? 1 : 0
  return soc + nvme + phy
})
</script>

<template>
  <ScoreFrameCard
    measure-no="01"
    :title="t.title"
    :highlighted="true"
  >
    <template #actions>
      <span :class="['domain-pill', isInConcertPitch ? 'domain-harmony' : 'domain-warm']">
        {{ governingDomain }}
      </span>
    </template>

    <!-- Upper Split: Korg 442Hz Arc Tuner + Smart-Fan Breath -->
    <div class="tuner-breath-grid">
      <!-- Korg 442Hz Chromatic Thermal Tuner -->
      <div class="korg-tuner-well">
        <div class="tuner-top-row">
          <span class="sub-heading tabular-nums">A4 = 442Hz</span>
          <span :class="['pitch-badge', isInConcertPitch ? 'badge-ok' : 'badge-hot']">
            {{ isInConcertPitch ? t.pitchOk : t.pitchHot }}
          </span>
        </div>

        <div class="tuner-dial-wrap">
          <svg
            class="korg-dial-svg"
            viewBox="0 0 244 124"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            role="img"
            :aria-label="`${t.effLabel} ${effTemp.toFixed(1)}°C`"
          >
            <g class="korg-bezel-ticks">
              <line
                v-for="tk in tunerTicks"
                :key="tk.idx"
                :x1="tk.x1"
                :y1="tk.y1"
                :x2="tk.x2"
                :y2="tk.y2"
                :stroke="tk.isCenter ? 'var(--uji-matcha-stroke)' : 'var(--ink-secondary)'"
                :stroke-opacity="tk.isCenter ? 0.95 : tk.isMajor ? 0.55 : 0.28"
                :stroke-width="tk.isCenter ? 2.2 : tk.isMajor ? 1.5 : 1"
                stroke-linecap="round"
              />
            </g>

            <!-- Main Arc Track (R=84 around cx=122, cy=112) -->
            <path
              d="M 39.3 97.4 A 84 84 0 0 1 204.7 97.4"
              stroke="var(--border-card)"
              stroke-width="9"
              stroke-linecap="round"
            />
            <!-- Cool Zone -->
            <path
              d="M 39.3 97.4 A 84 84 0 0 1 68 47.7"
              stroke="var(--ribbon-blue-stroke)"
              stroke-opacity="0.78"
              stroke-width="7.5"
              stroke-linecap="round"
            />
            <!-- 442 Hz Matcha Concert Zone -->
            <path
              d="M 74 43.2 A 84 84 0 0 1 163 39"
              stroke="var(--uji-matcha-stroke)"
              stroke-width="8.5"
              stroke-linecap="round"
            />
            <!-- Warm Amber Zone -->
            <path
              d="M 169 43 A 84 84 0 0 1 195.5 71"
              stroke="var(--amber-rosin-stroke)"
              stroke-width="7.5"
              stroke-linecap="round"
            />
            <!-- Sharp Crimson Zone -->
            <path
              d="M 199 77 A 84 84 0 0 1 204.7 97.4"
              stroke="var(--sakura-crimson)"
              stroke-width="7.5"
              stroke-linecap="round"
            />

            <polygon points="122,2 116.5,11 127.5,11" fill="var(--uji-matcha-stroke)" />

            <!-- Crisp >= 13px Scale Labels -->
            <text x="6" y="114" class="dial-label tabular-nums">25°</text>
            <text x="208" y="114" class="dial-label dial-sharp tabular-nums">85°</text>

            <!-- Damped Brass Needle -->
            <g
              class="tuner-needle"
              :style="{
                transform: `rotate(${needleAngleDeg}deg)`,
                transformOrigin: '122px 112px',
              }"
            >
              <line
                x1="122"
                y1="112"
                x2="122"
                y2="30"
                stroke="var(--brass-gold)"
                stroke-width="3"
                stroke-linecap="round"
              />
              <circle cx="122" cy="40" r="3" fill="var(--euphonium-copper)" />
            </g>

            <circle cx="122" cy="112" r="7.5" fill="var(--bg-card)" stroke="var(--brass-gold)" stroke-width="2.8" />
            <circle cx="122" cy="112" r="2.8" fill="var(--brass-gold)" />
          </svg>
        </div>

        <div class="tuner-readout-line">
          <span class="field-label">{{ t.effLabel }}</span>
          <strong :class="['hero-numeral', 'tabular-nums', `tone-${effTone}`]">
            {{ formatTemp(thermals?.effective_c) }}
          </strong>
        </div>
      </div>

      <!-- Smart-Fan Breath Panel (Clean, Zero Repeated 53.6%, Single-Line Dynamic!) -->
      <div class="breath-panel-well">
        <div class="tuner-top-row">
          <span class="sub-heading">{{ t.breathLabel }}</span>
          <span :class="['pitch-badge', 'tabular-nums', isManualFan ? 'badge-warn' : 'badge-ok']">
            {{ isManualFan ? t.modeManual(fan?.override_remain_sec ?? 0) : t.modeAuto }}
          </span>
        </div>

        <div class="breath-hero-line">
          <strong class="hero-numeral tabular-nums">{{ formatPct(fan?.duty_pct) }}</strong>
          <div :class="['dynamic-inline-pill', `crest-${dynamicInfo.tone}`]">
            <span class="dynamic-glyph crest-mark">{{ dynamicInfo.mark }}</span>
            <span class="crest-text">{{ dynamicInfo.label }}</span>
          </div>
        </div>

        <div class="breath-meter-track" role="progressbar" :aria-valuenow="Math.round(fanDuty)">
          <div
            class="breath-meter-fill"
            :style="{ width: `${Math.min(100, Math.max(0, fanDuty))}%` }"
          ></div>
        </div>

        <!-- 3x2 Non-Clipping Breath Preset Grid (>= 13px!) -->
        <div class="preset-grid" role="group" aria-label="Fan Presets">
          <button
            v-for="preset in breathPresets"
            :key="preset.label"
            type="button"
            :disabled="fanBusy"
            :class="['breath-pill', 'tabular-nums', { 'breath-pill-active': isPresetActive(preset) }]"
            @click="selectPreset(preset)"
          >
            <span>{{ preset.label }}</span>
            <em v-if="preset.mark" class="dynamic-glyph pill-dyn">{{ preset.mark }}</em>
          </button>

          <button
            type="button"
            :class="['breath-pill', { 'breath-pill-active': showCustomPanel }]"
            @click="showCustomPanel = !showCustomPanel"
          >
            {{ t.presetFine }} {{ showCustomPanel ? '▴' : '▾' }}
          </button>
        </div>

        <div v-if="showCustomPanel" class="custom-breath-drawer">
          <div class="slider-row">
            <label class="slider-label tabular-nums" for="fan-custom-range">
              {{ t.manualDutyLabel }} <strong>{{ customDuty }}%</strong>
            </label>
            <input
              id="fan-custom-range"
              v-model.number="customDuty"
              class="brass-slider"
              type="range"
              min="20"
              max="100"
              step="5"
            />
          </div>
          <div class="ttl-action-row">
            <div class="ttl-pills">
              <button
                v-for="opt in ttlOptions"
                :key="opt.sec"
                type="button"
                :class="['ttl-chip', 'tabular-nums', { 'ttl-chip-active': customTtl === opt.sec }]"
                @click="customTtl = opt.sec"
              >
                {{ opt.label }}
              </button>
            </div>
            <button
              type="button"
              class="apply-fan-btn"
              :disabled="fanBusy"
              @click="submitCustomFan"
            >
              {{ t.applyBtn }}
            </button>
          </div>
        </div>

        <p v-if="fanError" class="fan-error-msg">{{ fanError }}</p>
      </div>
    </div>

    <!-- Strictly Single-Line Thermal Summary + Collapsible 11-Sensor Disclosure -->
    <div class="thermal-summary-strip">
      <div class="summary-temps tabular-nums">
        <span>SoC {{ formatTemp(thermals?.soc_max_c) }}</span>
        <span class="sum-dot">·</span>
        <span>
          NVMe {{ formatTemp(thermals?.nvme_max_c)
          }}<span class="comp-sub"> / {{ formatTemp(nvmeCompositeC) }}</span>
        </span>
        <template v-if="thermals?.board_phy_c != null">
          <span class="sum-dot phy-sub">·</span>
          <span class="phy-sub">{{ t.phyWord }} {{ formatTemp(thermals.board_phy_c) }}</span>
        </template>
      </div>

      <button
        type="button"
        class="expand-sensors-btn"
        @click="showAllSensors = !showAllSensors"
      >
        {{ t.expandSensors(totalSensorCount, showAllSensors) }}
      </button>
    </div>

    <div v-if="showAllSensors" class="all-sensors-drawer">
      <div
        v-for="sensor in thermals?.nvme_sensors ?? []"
        :key="`nvme-${sensor.label}`"
        :class="['sensor-chip', { 'sensor-hotspot': Math.abs(sensor.temp_c - nvmeMax) < 0.25 }]"
      >
        <span class="sensor-name">{{ localizeNvmeSensorName(sensor.label, locale) }}</span>
        <strong :class="['sensor-val', 'tabular-nums', `tone-${classifyTempTone(sensor.temp_c, true)}`]">
          {{ formatTemp(sensor.temp_c) }}
        </strong>
      </div>

      <div
        v-for="zone in thermals?.soc_zones ?? []"
        :key="zone.zone"
        class="sensor-chip"
      >
        <span class="sensor-name">{{ shortSocLabel(zone) }}</span>
        <strong :class="['sensor-val', 'tabular-nums', `tone-${classifyTempTone(zone.temp_c, false)}`]">
          {{ formatTemp(zone.temp_c) }}
        </strong>
      </div>

      <div v-if="thermals?.board_phy_c != null" class="sensor-chip">
        <span class="sensor-name">2.5G PHY</span>
        <strong :class="['sensor-val', 'tabular-nums', `tone-${classifyTempTone(thermals.board_phy_c, false)}`]">
          {{ formatTemp(thermals.board_phy_c) }}
        </strong>
      </div>
    </div>
  </ScoreFrameCard>
</template>

<style scoped>
.domain-pill {
  display: inline-flex;
  align-items: center;
  padding: 4px 11px;
  border-radius: var(--radius-pill);
  font-size: 0.82rem;
  font-weight: 700;
  white-space: nowrap;
}

.domain-harmony {
  background: var(--uji-matcha-soft);
  color: var(--uji-matcha);
}

.domain-warm {
  background: var(--amber-rosin-soft);
  color: var(--amber-rosin);
}

.tuner-breath-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 12px;
}

.korg-tuner-well,
.breath-panel-well {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-width: 0;
  padding: 12px 14px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
}

.tuner-top-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sub-heading {
  font-size: 0.84rem;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.pitch-badge {
  padding: 2px 9px;
  border-radius: var(--radius-pill);
  font-size: 0.8125rem;
  font-weight: 700;
  white-space: nowrap;
}

.badge-ok {
  background: var(--uji-matcha-soft);
  color: var(--uji-matcha);
}

.badge-warn {
  background: var(--amber-rosin-soft);
  color: var(--amber-rosin);
}

.badge-hot {
  background: var(--sakura-crimson-soft);
  color: var(--sakura-crimson);
}

.tuner-dial-wrap {
  display: flex;
  justify-content: center;
  margin: 6px 0;
}

.korg-dial-svg {
  width: 100%;
  max-width: 236px;
  height: auto;
}

.dial-label {
  font-size: 14px;
  font-weight: 700;
  fill: var(--ink-secondary);
}

.dial-sharp {
  fill: var(--sakura-crimson);
}

.tuner-needle {
  transition: transform 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}

.tuner-readout-line {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px dashed var(--border-subtle);
}

.field-label {
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--ink-secondary);
}

.hero-numeral {
  font-size: 1.72rem;
  font-weight: 800;
  line-height: 1.1;
  letter-spacing: -0.02em;
}

.breath-hero-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin: 12px 0 10px;
}

.dynamic-inline-pill {
  display: inline-flex;
  align-items: baseline;
  gap: 7px;
  padding: 6px 12px;
  border-radius: 10px;
  background: var(--bg-card);
  border: 1px solid var(--border-brass);
  white-space: nowrap;
}

.crest-mark {
  font-size: 1.38rem;
  line-height: 1;
  color: var(--brass-ink);
}

.crest-warm .crest-mark {
  color: var(--amber-rosin);
}

.crest-crimson .crest-mark {
  color: var(--sakura-crimson);
}

.crest-text {
  font-size: 0.84rem;
  font-weight: 700;
  color: var(--ink-secondary);
}

.breath-meter-track {
  width: 100%;
  height: 9px;
  border-radius: var(--radius-pill);
  background: var(--bg-card);
  border: 1px solid var(--border-subtle);
  overflow: hidden;
  margin-bottom: 11px;
}

.breath-meter-fill {
  height: 100%;
  border-radius: var(--radius-pill);
  background: linear-gradient(90deg, var(--uji-matcha-stroke), var(--brass-gold) 65%, var(--euphonium-copper));
  transition: width 0.4s ease;
}

.preset-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}

.breath-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  min-height: 36px;
  padding: 5px 8px;
  border-radius: 8px;
  border: 1px solid var(--border-card);
  background: var(--bg-card);
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
  transition:
    background-color 0.15s ease,
    color 0.15s ease,
    border-color 0.15s ease;
}

.breath-pill:hover:not(:disabled) {
  border-color: var(--brass-gold);
  color: var(--ink-primary);
}

.breath-pill-active {
  background: var(--pill-active-bg);
  border-color: var(--pill-active-border);
  color: var(--pill-active-ink);
}

.breath-pill-active:hover:not(:disabled) {
  color: var(--pill-active-ink);
}

.pill-dyn {
  font-size: 0.9rem;
}

.custom-breath-drawer {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--border-subtle);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.slider-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.slider-label {
  font-size: 0.83rem;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.brass-slider {
  flex: 1;
  accent-color: var(--brass-gold);
}

.ttl-action-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.ttl-pills {
  display: flex;
  gap: 6px;
}

.ttl-chip {
  min-height: 36px;
  padding: 5px 11px;
  border-radius: 7px;
  border: 1px solid var(--border-card);
  background: var(--bg-card);
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--ink-secondary);
}

.ttl-chip-active {
  border-color: var(--pill-active-border);
  color: var(--pill-active-ink);
  background: var(--pill-active-bg);
}

.apply-fan-btn {
  min-height: 36px;
  padding: 5px 14px;
  border-radius: 7px;
  border: 1px solid var(--pill-active-border);
  background: var(--pill-active-bg);
  color: var(--pill-active-ink);
  font-size: 0.83rem;
  font-weight: 700;
}

.fan-error-msg {
  margin: 6px 0 0;
  font-size: 0.82rem;
  color: var(--sakura-crimson);
}

.thermal-summary-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: nowrap;
  gap: 8px;
  margin-top: auto;
  padding: 9px 12px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
}

.summary-temps {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  min-width: 0;
  overflow: hidden;
}

.sum-dot {
  opacity: 0.45;
}

.comp-sub {
  color: var(--ink-secondary);
}

.expand-sensors-btn {
  padding: 4px 10px;
  min-height: 32px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--border-card);
  background: var(--bg-card);
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--brass-ink);
  white-space: nowrap;
  flex-shrink: 0;
}

.expand-sensors-btn:hover {
  border-color: var(--brass-gold);
}

.all-sensors-drawer {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 7px;
  margin-top: 10px;
}

.sensor-chip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  min-width: 0;
}

.sensor-hotspot {
  border-color: var(--border-brass);
  background: var(--brass-gold-soft);
}

.sensor-name {
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sensor-val {
  font-size: 0.85rem;
  font-weight: 700;
  flex-shrink: 0;
}

@media (max-width: 680px) {
  .tuner-breath-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .comp-sub,
  .phy-sub {
    display: none;
  }

  .all-sensors-drawer {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .breath-pill,
  .ttl-chip,
  .apply-fan-btn,
  .expand-sensors-btn {
    min-height: 40px;
    font-size: 0.84rem;
  }
}

@media (max-width: 420px) {
  .thermal-summary-strip {
    padding: 8px 9px;
    gap: 6px;
  }

  .summary-temps {
    font-size: 0.8125rem;
    gap: 5px;
  }

  .expand-sensors-btn {
    min-height: 34px;
    padding: 4px 8px;
    font-size: 0.8125rem;
  }
}
</style>
