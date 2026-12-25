<script setup lang="ts">
import { computed } from 'vue'
import type { HibikeLocale, HibikeTheme, LiveSnapshot, RefreshCadence } from '@/types/telemetry'
import type { StreamConnectionState } from '@/composables/useTelemetryStream'
import { HIBIKE_MESSAGES, localizeDynamicCompact } from '@/i18n/locales'
import { classifyTempTone, formatTemp } from '@/utils/formatters'
import EuphoniumValveEmblem from '@/components/svg/EuphoniumValveEmblem.vue'

interface Props {
  snapshot: LiveSnapshot | null
  theme: HibikeTheme
  locale: HibikeLocale
  cadence: RefreshCadence
  connectionState: StreamConnectionState
  beatTick: number
}

interface Emits {
  toggleTheme: []
  changeLocale: [locale: HibikeLocale]
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].masthead)

const localeOptions: Array<{ code: HibikeLocale; label: string }> = [
  { code: 'zh', label: '中' },
  { code: 'ja', label: '日' },
  { code: 'en', label: 'EN' },
]

const valveLoads = computed<[number, number, number, number]>(() => {
  const cores = props.snapshot?.cpu.cores ?? []
  return [
    cores[0]?.usage_pct ?? 0,
    cores[1]?.usage_pct ?? 0,
    cores[2]?.usage_pct ?? 0,
    cores[3]?.usage_pct ?? 0,
  ]
})

const effTemp = computed(() => props.snapshot?.thermals.effective_c ?? null)
const effTone = computed(() => classifyTempTone(effTemp.value, false))
const fanDuty = computed(() => props.snapshot?.fan.duty_pct ?? 0)
const fanDynamic = computed(() =>
  localizeDynamicCompact(props.snapshot?.fan.dynamic_mark, fanDuty.value, props.locale),
)

const dotClass = computed(() => {
  switch (props.connectionState) {
    case 'live':
    case 'polling':
      return 'dot-live'
    case 'paused':
      return 'dot-paused'
    case 'error':
      return 'dot-err'
    default:
      return 'dot-warn'
  }
})
</script>

<template>
  <!-- Single-line >= 13px pinned mobile bar — zero tiny 2-line stacks! -->
  <div class="mobile-sticky-tuner">
    <div class="mobile-tuner-left">
      <EuphoniumValveEmblem
        :valve-loads="valveLoads"
        :beat-tick="beatTick"
        :is-live="connectionState === 'live'"
        :tooltip="t.euphoniumTitle"
        compact
      />
      <span :class="['conn-dot', dotClass]"></span>
      <div class="mobile-quick-telemetry tabular-nums">
        <span :class="['quick-temp', `tone-${effTone}`]">{{ formatTemp(effTemp) }}</span>
        <span class="quick-sep">·</span>
        <span class="quick-fan">
          <span class="dynamic-glyph">{{ fanDynamic.mark }}</span>
          {{ fanDuty.toFixed(0) }}%
        </span>
      </div>
    </div>

    <div class="mobile-tuner-actions">
      <div class="mobile-lang-switch" role="group" aria-label="Language">
        <button
          v-for="opt in localeOptions"
          :key="opt.code"
          type="button"
          :class="['mobile-lang-btn', { 'mobile-lang-active': locale === opt.code }]"
          @click="emit('changeLocale', opt.code)"
        >
          {{ opt.label }}
        </button>
      </div>

      <button
        type="button"
        class="mobile-theme-icon-btn"
        :aria-label="t.themeToggleAria"
        @click="emit('toggleTheme')"
      >
        <span aria-hidden="true">{{ theme === 'light' ? '☀' : '☾' }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.mobile-sticky-tuner {
  display: none;
}

@media (max-width: 767px) {
  .mobile-sticky-tuner {
    position: sticky;
    top: 0;
    z-index: 50;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 7px 12px;
    margin: -10px -12px 10px;
    background: var(--bg-header-glass);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border-card);
  }

  .mobile-tuner-left {
    display: flex;
    align-items: center;
    gap: 7px;
    min-width: 0;
    flex: 1;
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

  .mobile-quick-telemetry {
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 0.86rem;
    font-weight: 800;
    white-space: nowrap;
    overflow: hidden;
  }

  .quick-sep {
    opacity: 0.45;
  }

  .quick-fan {
    color: var(--brass-ink);
  }

  .mobile-tuner-actions {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
  }

  .mobile-lang-switch {
    display: inline-flex;
    align-items: center;
    padding: 2px;
    min-height: 40px;
    border-radius: var(--radius-pill);
    background: var(--bg-well);
    border: 1px solid var(--border-card);
  }

  .mobile-lang-btn {
    min-width: 30px;
    height: 34px;
    padding: 0 6px;
    border: 1px solid transparent;
    border-radius: var(--radius-pill);
    background: transparent;
    font-size: 0.82rem;
    font-weight: 800;
    color: var(--ink-secondary);
  }

  .mobile-lang-active {
    background: var(--pill-active-bg);
    border-color: var(--pill-active-border);
    color: var(--pill-active-ink);
  }

  .mobile-theme-icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 40px;
    height: 40px;
    padding: 0;
    border-radius: 50%;
    border: 1px solid var(--border-brass);
    background: var(--bg-card-elevated);
    color: var(--brass-ink);
    font-size: 1.05rem;
    flex-shrink: 0;
  }
}

@media (max-width: 420px) {
  .mobile-sticky-tuner {
    gap: 5px;
    padding: 6px 9px;
    margin: -10px -12px 10px;
  }

  .mobile-tuner-left {
    gap: 5px;
  }

  .mobile-quick-telemetry {
    gap: 4px;
    font-size: 0.82rem;
  }

  .mobile-tuner-actions {
    gap: 4px;
  }

  .mobile-lang-switch {
    min-height: 36px;
  }

  .mobile-lang-btn {
    min-width: 26px;
    height: 32px;
    padding: 0 5px;
  }

  .mobile-theme-icon-btn {
    width: 36px;
    height: 36px;
    font-size: 0.98rem;
  }
}
</style>
