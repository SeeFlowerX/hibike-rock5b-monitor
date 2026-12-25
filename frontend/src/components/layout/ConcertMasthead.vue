<script setup lang="ts">
import { computed } from 'vue'
import type {
  HibikeLocale,
  HibikeTheme,
  LiveSnapshot,
  MovementFilter,
  RefreshCadence,
} from '@/types/telemetry'
import type { StreamConnectionState } from '@/composables/useTelemetryStream'
import { HIBIKE_MESSAGES, localizePowerBadge, localizeSingleMotto } from '@/i18n/locales'
import { formatUptime, formatUptimeCompact, formatVolts } from '@/utils/formatters'
import EuphoniumValveEmblem from '@/components/svg/EuphoniumValveEmblem.vue'
import UjiHorizonBackdrop from '@/components/svg/UjiHorizonBackdrop.vue'
import MusicalClefIcon from '@/components/svg/MusicalClefIcon.vue'

interface Props {
  snapshot: LiveSnapshot | null
  theme: HibikeTheme
  locale: HibikeLocale
  cadence: RefreshCadence
  connectionState: StreamConnectionState
  beatTick: number
  activeMovement: MovementFilter
}

interface Emits {
  toggleTheme: []
  changeLocale: [locale: HibikeLocale]
  changeCadence: [cadence: RefreshCadence]
  changeMovement: [movement: MovementFilter]
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].masthead)

const localeOptions: Array<{ code: HibikeLocale; label: string }> = [
  { code: 'zh', label: '中' },
  { code: 'ja', label: '日' },
  { code: 'en', label: 'EN' },
]

const cadenceOptions = computed<
  Array<{ value: RefreshCadence; label: string; isTacet?: boolean }>
>(() => [
  { value: '1s', label: t.value.cadence1s },
  { value: '3s', label: '3s' },
  { value: '5s', label: '5s' },
  { value: 'paused', label: t.value.cadencePaused, isTacet: true },
])

const movementTabs = computed<Array<{ id: MovementFilter; label: string }>>(() => [
  { id: 'all', label: t.value.movements.all },
  { id: 'tuner', label: t.value.movements.tuner },
  { id: 'ensemble', label: t.value.movements.ensemble },
  { id: 'history', label: t.value.movements.history },
  { id: 'roster', label: t.value.movements.roster },
])

const valveLoads = computed<[number, number, number, number]>(() => {
  const cores = props.snapshot?.cpu.cores ?? []
  return [
    cores[0]?.usage_pct ?? 0,
    cores[1]?.usage_pct ?? 0,
    cores[2]?.usage_pct ?? 0,
    cores[3]?.usage_pct ?? 0,
  ]
})

const powerQuartet = computed(() => props.snapshot?.power.profile !== 'full_octet')
const powerDroop = computed(() => props.snapshot?.power.voltage_health === 'droop_warn')
const localizedPower = computed(() => localizePowerBadge(props.snapshot?.power, props.locale))
const mobileVinChip = computed(() => {
  const v = props.snapshot?.power.vin_v
  if (v == null || !Number.isFinite(v)) return null
  return `VIN ${formatVolts(v, 2)}`
})

const shortKernel = computed(() => {
  const raw = props.snapshot?.system.kernel ?? '6.18.65'
  return `Linux ${raw.split('-')[0]}`
})

const connectionBadge = computed(() => {
  const m = t.value
  switch (props.connectionState) {
    case 'live':
      return { text: m.liveFull, shortText: m.liveShort, dotClass: 'dot-live' }
    case 'polling':
      return { text: m.pollingFull, shortText: m.pollingFull, dotClass: 'dot-live' }
    case 'paused':
      return { text: m.pausedFull, shortText: m.pausedFull, dotClass: 'dot-paused' }
    case 'reconnecting':
      return { text: m.reconnectingFull, shortText: m.reconnectingFull, dotClass: 'dot-warn' }
    case 'error':
      return { text: m.errorFull, shortText: m.errorFull, dotClass: 'dot-err' }
    default:
      return { text: m.connectingFull, shortText: m.connectingFull, dotClass: 'dot-warn' }
  }
})

const singleMotto = computed(() => localizeSingleMotto(props.snapshot?.motto, props.locale))
</script>

<template>
  <header class="masthead-shell">
    <div class="concert-banner">
      <UjiHorizonBackdrop :theme="theme" />

      <div class="banner-inner">
        <!-- Left Identity: Title + 1 Single-Line Spec Bar -->
        <div class="banner-identity">
          <EuphoniumValveEmblem
            class="desktop-emblem"
            :valve-loads="valveLoads"
            :beat-tick="beatTick"
            :is-live="connectionState === 'live'"
            :tooltip="t.euphoniumTitle"
          />

          <div class="identity-copy">
            <div class="headline-row">
              <h1 class="banner-headline serif-score">
                {{ t.headlinePrefix }}{{ snapshot?.system.model ?? 'Radxa ROCK 5B' }}
              </h1>
              <span
                :class="[
                  'power-mode-pill',
                  'tabular-nums',
                  powerDroop ? 'pill-droop' : powerQuartet ? 'pill-quartet' : 'pill-octet',
                ]"
              >
                {{ localizedPower }}
              </span>
            </div>

            <!-- Single-Line Spec Summary (No multi-row chip pile, zero double dots!) -->
            <div class="single-spec-line tabular-nums">
              <span
                :class="[
                  'mobile-only-model',
                  mobileVinChip ? (powerDroop ? 'spec-vin-warn' : 'spec-vin-ok') : '',
                ]"
              >
                {{ mobileVinChip ?? 'ROCK 5B' }}
              </span>
              <span class="desktop-only-spec">{{ shortKernel }}</span>
              <span class="spec-dot desktop-only-spec">·</span>
              <span class="desktop-only-spec">Armbian {{ snapshot?.system.armbian_version ?? '26.11.3' }}</span>
              <span class="spec-dot">·</span>
              <span>{{ snapshot?.network.primary_ip ?? '10.55.0.2' }}</span>
              <span class="spec-dot">·</span>
              <span class="desktop-only-spec">
                {{ t.uptimePrefix }} {{ formatUptime(snapshot?.system.uptime_sec) }}
              </span>
              <span class="mobile-only-model">
                {{ t.uptimePrefix }} {{ formatUptimeCompact(snapshot?.system.uptime_sec) }}
              </span>
            </div>
          </div>
        </div>

        <!-- Right Controls: 1 Single-Line Motto + Toolbar -->
        <div class="banner-controls">
          <div :class="['single-motto-bar', `motto-${singleMotto.level}`]">
            <span class="serif-score">{{ singleMotto.text }}</span>
          </div>

          <div class="toolbar-row">
            <div class="metronome-bar" role="group" aria-label="Refresh Cadence">
              <span class="conn-indicator">
                <span :class="['conn-dot', connectionBadge.dotClass]"></span>
                <span class="conn-label-full tabular-nums">{{ connectionBadge.text }}</span>
                <span class="conn-label-short tabular-nums">{{ connectionBadge.shortText }}</span>
              </span>
              <button
                v-for="opt in cadenceOptions"
                :key="opt.value"
                type="button"
                :class="['cadence-pill', 'tabular-nums', { 'cadence-active': cadence === opt.value }]"
                @click="emit('changeCadence', opt.value)"
              >
                <MusicalClefIcon v-if="opt.isTacet" kind="tacet" :size="12" class="pill-tacet-svg" />
                <span>{{ opt.label }}</span>
              </button>
            </div>

            <div class="desktop-lang-bar" role="group" aria-label="Language Switcher">
              <button
                v-for="opt in localeOptions"
                :key="opt.code"
                type="button"
                :class="['lang-pill', { 'lang-pill-active': locale === opt.code }]"
                @click="emit('changeLocale', opt.code)"
              >
                {{ opt.label }}
              </button>
            </div>

            <button
              type="button"
              class="theme-toggle-btn desktop-theme-btn"
              :aria-label="t.themeToggleAria"
              @click="emit('toggleTheme')"
            >
              <span class="theme-icon" aria-hidden="true">{{ theme === 'light' ? '☀' : '☾' }}</span>
              <span>{{ theme === 'light' ? t.themeLight : t.themeDark }}</span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Mobile Movement Filter Tabs -->
    <nav class="mobile-movement-nav pill-scroll-strip" aria-label="Movement Filter">
      <button
        v-for="tab in movementTabs"
        :key="tab.id"
        type="button"
        :class="['movement-tab', { 'movement-tab-active': activeMovement === tab.id }]"
        @click="emit('changeMovement', tab.id)"
      >
        {{ tab.label }}
      </button>
    </nav>
  </header>
</template>

<style scoped>
.masthead-shell {
  width: 100%;
  min-width: 0;
  margin-bottom: 16px;
}

.mobile-movement-nav,
.conn-label-short,
.mobile-only-model {
  display: none;
}

.concert-banner {
  position: relative;
  background: var(--bg-card);
  border: 1px solid var(--border-brass);
  border-radius: var(--radius-card);
  box-shadow: var(--shadow-card);
  padding: 15px 20px;
  overflow: hidden;
}

.banner-inner {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.banner-identity {
  display: flex;
  align-items: center;
  gap: 16px;
  min-width: 0;
  flex: 1 1 440px;
}

.identity-copy {
  min-width: 0;
  flex: 1;
}

.headline-row {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 10px;
  margin-bottom: 5px;
}

.banner-headline {
  margin: 0;
  font-size: clamp(1.18rem, 1.55vw, 1.42rem);
  font-weight: 800;
  color: var(--ink-primary);
  line-height: 1.24;
  white-space: nowrap;
}

.power-mode-pill {
  display: inline-flex;
  align-items: center;
  padding: 3px 11px;
  border-radius: var(--radius-pill);
  font-size: 0.82rem;
  font-weight: 700;
  border: 1px solid var(--border-brass);
  white-space: nowrap;
}

.pill-quartet {
  background: var(--uji-matcha-soft);
  color: var(--uji-matcha);
  border-color: rgba(27, 94, 60, 0.34);
}

.pill-octet {
  background: var(--brass-gold-soft);
  color: var(--brass-ink);
}

.pill-droop {
  background: var(--amber-rosin-soft);
  color: var(--amber-rosin);
  border-color: var(--amber-rosin-stroke);
}

.spec-vin-ok {
  color: var(--uji-matcha);
  font-weight: 700;
}

.spec-vin-warn {
  color: var(--amber-rosin);
  font-weight: 700;
}

.single-spec-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  font-size: 0.86rem;
  font-weight: 600;
  color: var(--ink-secondary);
}

.spec-dot {
  opacity: 0.48;
}

.banner-controls {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 8px;
  min-width: 0;
  flex: 0 1 auto;
}

.single-motto-bar {
  padding: 6px 13px;
  border-radius: 10px;
  background: var(--bg-well);
  border-left: 3px solid var(--uji-matcha);
  border-top: 1px solid var(--border-subtle);
  border-right: 1px solid var(--border-subtle);
  border-bottom: 1px solid var(--border-subtle);
  font-size: 0.9rem;
  font-weight: 700;
  color: var(--ink-primary);
  max-width: 100%;
}

.motto-warm {
  border-left-color: var(--amber-rosin);
}

.motto-alert {
  border-left-color: var(--sakura-crimson);
}

.toolbar-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  max-width: 100%;
}

.metronome-bar,
.desktop-lang-bar {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 3px 4px;
  border-radius: var(--radius-pill);
  background: var(--bg-well);
  border: 1px solid var(--border-card);
  max-width: 100%;
}

.conn-indicator {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 9px 0 7px;
  border-right: 1px solid var(--border-subtle);
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.conn-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.dot-live {
  background: var(--uji-matcha-stroke);
  box-shadow: 0 0 0 3px var(--uji-matcha-soft);
  animation: metronomeBlink 1.1s ease-in-out infinite;
}

.dot-paused {
  background: var(--ink-secondary);
}

.dot-warn {
  background: var(--amber-rosin-stroke);
}

.dot-err {
  background: var(--sakura-crimson);
}

@keyframes metronomeBlink {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.45;
  }
}

.cadence-pill,
.lang-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border: 1px solid transparent;
  background: transparent;
  padding: 5px 11px;
  border-radius: var(--radius-pill);
  font-size: 0.83rem;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
  transition:
    background-color 0.16s ease,
    color 0.16s ease,
    border-color 0.16s ease;
}

.lang-pill {
  min-width: 34px;
  padding: 5px 10px;
}

.cadence-pill:hover,
.lang-pill:hover {
  color: var(--ink-primary);
}

.cadence-active,
.lang-pill-active {
  background: var(--pill-active-bg);
  color: var(--pill-active-ink);
  border-color: var(--pill-active-border);
}

.cadence-active:hover,
.lang-pill-active:hover {
  color: var(--pill-active-ink);
}

.pill-tacet-svg {
  margin-top: -1px;
}

.theme-toggle-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 36px;
  padding: 6px 14px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--border-brass);
  background: var(--bg-card-elevated);
  color: var(--ink-primary);
  font-size: 0.85rem;
  font-weight: 700;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
  transition:
    background-color 0.18s ease,
    border-color 0.18s ease;
}

.theme-toggle-btn:hover {
  background: var(--brass-gold-soft);
}

.theme-icon {
  color: var(--brass-ink);
  font-size: 0.98rem;
}

@media (max-width: 1120px) {
  .banner-controls {
    align-items: flex-start;
    width: 100%;
  }
}

@media (max-width: 767px) {
  .masthead-shell {
    margin-bottom: 10px;
  }

  .desktop-emblem,
  .desktop-theme-btn,
  .desktop-lang-bar,
  .banner-headline,
  .desktop-only-spec,
  .single-motto-bar,
  .conn-label-full {
    display: none;
  }

  .conn-label-short,
  .mobile-only-model {
    display: inline;
  }

  .concert-banner {
    padding: 10px 12px;
    border-radius: 13px;
  }

  .banner-inner {
    gap: 8px;
  }

  .headline-row {
    display: none;
  }

  .single-spec-line {
    font-size: 0.82rem;
    gap: 5px;
    white-space: nowrap;
    overflow-x: auto;
    flex-wrap: nowrap;
    scrollbar-width: none;
  }

  .single-spec-line::-webkit-scrollbar {
    display: none;
  }

  .toolbar-row,
  .banner-controls {
    width: 100%;
  }

  .metronome-bar {
    display: flex;
    width: 100%;
    justify-content: space-between;
    padding: 3px 4px;
  }

  .conn-indicator {
    padding: 0 7px 0 6px;
    font-size: 0.82rem;
  }

  .cadence-pill {
    flex: 1;
    min-height: 38px;
    padding: 5px 6px;
    font-size: 0.83rem;
  }

  .mobile-movement-nav {
    display: flex;
    margin-top: 8px;
    padding: 2px 1px;
  }

  .movement-tab {
    min-height: 40px;
    padding: 7px 14px;
    border-radius: var(--radius-pill);
    border: 1px solid var(--border-card);
    background: var(--bg-card);
    color: var(--ink-secondary);
    font-size: 0.86rem;
    font-weight: 700;
    white-space: nowrap;
    flex-shrink: 0;
  }

  .movement-tab-active {
    background: var(--pill-active-bg);
    border-color: var(--pill-active-border);
    color: var(--pill-active-ink);
  }
}
</style>
