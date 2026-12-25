<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import type { MovementFilter } from '@/types/telemetry'
import { HIBIKE_MESSAGES } from '@/i18n/locales'
import { useTheme } from '@/composables/useTheme'
import { useLocale } from '@/composables/useLocale'
import { useTelemetryStream } from '@/composables/useTelemetryStream'
import { useHistoryScore } from '@/composables/useHistoryScore'
import MobileStickyBar from '@/components/layout/MobileStickyBar.vue'
import ConcertMasthead from '@/components/layout/ConcertMasthead.vue'
import TunerBreathMeasure from '@/components/measures/TunerBreathMeasure.vue'
import CpuEnsembleMeasure from '@/components/measures/CpuEnsembleMeasure.vue'
import GpuNpuMeasure from '@/components/measures/GpuNpuMeasure.vue'
import MemoryHarmonyMeasure from '@/components/measures/MemoryHarmonyMeasure.vue'
import NvmeVaultMeasure from '@/components/measures/NvmeVaultMeasure.vue'
import StaffHistorySection from '@/components/measures/StaffHistorySection.vue'
import NetworkRosterMeasure from '@/components/measures/NetworkRosterMeasure.vue'
import TopPerformersMeasure from '@/components/measures/TopPerformersMeasure.vue'
import RehearsalLogbookMeasure from '@/components/measures/RehearsalLogbookMeasure.vue'

const { theme, toggleTheme } = useTheme()
const { locale, setLocale } = useLocale()

const {
  snapshot,
  connectionState,
  cadence,
  beatTick,
  fanBusy,
  fanError,
  setCadence,
  applyFanControl,
} = useTelemetryStream()

const {
  selectedRange,
  history,
  events,
  historyLoading,
  setRange,
  reloadAll,
} = useHistoryScore()

const activeMovement = shallowRef<MovementFilter>('all')

const showTuner = computed(
  () => activeMovement.value === 'all' || activeMovement.value === 'tuner',
)
const showEnsemble = computed(
  () => activeMovement.value === 'all' || activeMovement.value === 'ensemble',
)
const showHistory = computed(
  () => activeMovement.value === 'all' || activeMovement.value === 'history',
)
const showRoster = computed(
  () => activeMovement.value === 'all' || activeMovement.value === 'roster',
)

const colophonText = computed(() => HIBIKE_MESSAGES[locale.value].colophon)
</script>

<template>
  <div class="score-page-container">
    <!-- Hoisted out of <header> so sticky top: 0 remains pinned across full page scroll! -->
    <MobileStickyBar
      :snapshot="snapshot"
      :theme="theme"
      :locale="locale"
      :cadence="cadence"
      :connection-state="connectionState"
      :beat-tick="beatTick"
      @toggle-theme="toggleTheme"
      @change-locale="setLocale"
    />

    <ConcertMasthead
      :snapshot="snapshot"
      :theme="theme"
      :locale="locale"
      :cadence="cadence"
      :connection-state="connectionState"
      :beat-tick="beatTick"
      :active-movement="activeMovement"
      @toggle-theme="toggleTheme"
      @change-locale="setLocale"
      @change-cadence="setCadence"
      @change-movement="activeMovement = $event"
    />

    <main class="conductor-bento-grid">
      <!-- Row 1: Hero Stage — Measure 01 (span 5) + Measure 02 (span 7) -->
      <div v-show="showTuner" class="bento-cell cell-tuner">
        <TunerBreathMeasure
          :thermals="snapshot?.thermals ?? null"
          :fan="snapshot?.fan ?? null"
          :locale="locale"
          :fan-busy="fanBusy"
          :fan-error="fanError"
          @control-fan="applyFanControl"
        />
      </div>

      <div v-show="showEnsemble" class="bento-cell cell-cpu">
        <CpuEnsembleMeasure
          :cpu="snapshot?.cpu ?? null"
          :power="snapshot?.power ?? null"
          :system="snapshot?.system ?? null"
          :locale="locale"
        />
      </div>

      <!-- Row 2: Resonance Trio — Measure 03, 04, 05 (span 4 each, equal height!) -->
      <div v-show="showEnsemble" class="bento-cell cell-third">
        <GpuNpuMeasure
          :gpu="snapshot?.gpu ?? null"
          :npu="snapshot?.npu ?? null"
          :locale="locale"
        />
      </div>

      <div v-show="showEnsemble" class="bento-cell cell-third">
        <MemoryHarmonyMeasure
          :memory="snapshot?.memory ?? null"
          :locale="locale"
        />
      </div>

      <div v-show="showEnsemble" class="bento-cell cell-third">
        <NvmeVaultMeasure
          :storage="snapshot?.storage ?? null"
          :locale="locale"
        />
      </div>

      <!-- Row 3: 5-Line Musical Staff Chronicle — Measure 06 (span 12) -->
      <div v-show="showHistory" class="bento-cell cell-full">
        <StaffHistorySection
          :history="history"
          :selected-range="selectedRange"
          :locale="locale"
          :loading="historyLoading"
          @change-range="setRange"
          @refresh-history="reloadAll"
        />
      </div>

      <!-- Row 4: Ensemble Operations — Measure 07, 08, 09 (span 4 each, equal height!) -->
      <div v-show="showRoster" class="bento-cell cell-third">
        <NetworkRosterMeasure
          :network="snapshot?.network ?? null"
          :services="snapshot?.services ?? []"
          :locale="locale"
        />
      </div>

      <div v-show="showRoster" class="bento-cell cell-third">
        <TopPerformersMeasure
          :processes="snapshot?.processes ?? null"
          :locale="locale"
        />
      </div>

      <div v-show="showRoster" class="bento-cell cell-third">
        <RehearsalLogbookMeasure
          :events="events"
          :locale="locale"
        />
      </div>
    </main>

    <footer class="score-colophon">
      <span class="serif-score">{{ colophonText.left }}</span>
      <span class="colophon-meta tabular-nums">{{ colophonText.right }}</span>
    </footer>
  </div>
</template>

<style scoped>
.score-page-container {
  width: 100%;
  max-width: 1720px;
  margin: 0 auto;
  padding: 16px 20px 24px;
  min-width: 0;
}

.conductor-bento-grid {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 15px;
  align-items: stretch;
  min-width: 0;
}

.bento-cell {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.cell-tuner {
  grid-column: span 5;
}

.cell-cpu {
  grid-column: span 7;
}

.cell-third {
  grid-column: span 4;
}

.cell-full {
  grid-column: 1 / -1;
}

.score-colophon {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 16px;
  margin-top: 18px;
  padding: 11px 6px 0;
  border-top: 1px solid var(--border-subtle);
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--ink-caption);
}

.colophon-meta {
  color: var(--ink-secondary);
}

@media (max-width: 1279px) {
  .conductor-bento-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .cell-tuner,
  .cell-cpu,
  .cell-full {
    grid-column: 1 / -1;
  }

  .cell-third {
    grid-column: span 1;
  }
}

@media (max-width: 767px) {
  .score-page-container {
    padding: 10px 12px 22px;
  }

  .conductor-bento-grid {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }

  .cell-tuner,
  .cell-cpu,
  .cell-third,
  .cell-full {
    grid-column: 1 / -1;
  }
}
</style>
