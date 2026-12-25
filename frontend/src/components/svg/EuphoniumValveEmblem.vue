<script setup lang="ts">
import { computed, shallowRef } from 'vue'

interface Props {
  valveLoads?: [number, number, number, number]
  beatTick?: number
  isLive?: boolean
  compact?: boolean
  tooltip?: string
}

const props = withDefaults(defineProps<Props>(), {
  valveLoads: () => [12, 8, 15, 6],
  beatTick: 0,
  isLive: true,
  compact: false,
  tooltip: '北宇治ユーフォニアム (4ピストン連動 · クリックで442Hz共鳴)',
})

const manualChord = shallowRef(false)
const chordSeq = shallowRef(0)

function triggerChord(): void {
  manualChord.value = true
  chordSeq.value += 1
  window.setTimeout(() => {
    manualChord.value = false
  }, 560)
}

/**
 * Computes piston travel (0..4.5 SVG px) for the 3 top action valves
 * and the 4th compensating side valve from live CPU core activity + beat pulse.
 */
const pistonOffsets = computed<[number, number, number, number]>(() => {
  if (manualChord.value) {
    return [4.4, 3.1, 4.4, 3.6]
  }
  const loads = props.valveLoads
  const beat = props.beatTick % 4
  const computeTravel = (pct: number, idx: number): number => {
    const clamped = Math.min(100, Math.max(0, pct || 0))
    const base = (clamped / 100) * 3.6
    const cadenceNudge = props.isLive && beat === idx ? 1.45 : 0
    return Number(Math.min(4.5, base + cadenceNudge).toFixed(2))
  }
  return [
    computeTravel(loads[0] ?? 0, 0),
    computeTravel(loads[1] ?? 0, 1),
    computeTravel(loads[2] ?? 0, 2),
    computeTravel(loads[3] ?? 0, 3),
  ]
})

const emblemClasses = computed(() => ({
  'euphonium-emblem': true,
  'euphonium-compact': props.compact,
  'euphonium-live': props.isLive,
  'euphonium-chord': manualChord.value,
}))
</script>

<template>
  <button
    type="button"
    :class="emblemClasses"
    :title="tooltip"
    aria-label="Kitauji 4-Valve Euphonium Emblem"
    @click="triggerChord"
  >
    <svg class="euphonium-svg" viewBox="0 0 92 92" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="euphBrassTube" x1="14" y1="12" x2="74" y2="82" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="var(--brass-gold)" />
          <stop offset="55%" stop-color="var(--euphonium-copper)" />
          <stop offset="100%" stop-color="var(--brass-ink)" />
        </linearGradient>
        <linearGradient id="euphBellCone" x1="16" y1="18" x2="42" y2="58" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="var(--brass-gold)" stop-opacity="0.48" />
          <stop offset="60%" stop-color="var(--euphonium-copper)" stop-opacity="0.26" />
          <stop offset="100%" stop-color="var(--ink-primary)" stop-opacity="0.14" />
        </linearGradient>
        <radialGradient id="euphBellThroat" cx="50%" cy="55%" r="55%">
          <stop offset="0%" stop-color="var(--brass-ink)" stop-opacity="0.72" />
          <stop offset="70%" stop-color="var(--brass-gold)" stop-opacity="0.4" />
          <stop offset="100%" stop-color="var(--bg-card)" stop-opacity="0.1" />
        </radialGradient>
      </defs>

      <!-- Medallion Score Ring -->
      <circle cx="46" cy="46" r="42.5" class="medallion-bg" />
      <circle cx="46" cy="46" r="39" class="medallion-ring" stroke-dasharray="3.2 2.4" />

      <!-- Expanding Golden Resonance Ripple on Chord Click -->
      <circle
        v-if="manualChord"
        :key="`ripple-${chordSeq}`"
        cx="30"
        cy="21"
        r="16"
        class="chord-ripple-ring"
      />

      <!-- Acoustic Soundwave Arcs above Flaring Bell -->
      <path
        class="sound-arc sound-arc-1"
        d="M 18 15 C 26 9.5, 38 9.5, 46 14.5"
        stroke="var(--brass-gold)"
        stroke-width="1.8"
        stroke-linecap="round"
      />
      <path
        class="sound-arc sound-arc-2"
        d="M 14 11 C 25 4.5, 41 4.5, 51 10.5"
        stroke="var(--brass-gold)"
        stroke-width="1.4"
        stroke-linecap="round"
      />

      <!-- Upright Willson Compensating Euphonium Outer Conical Bow & Main Wrap -->
      <path
        d="M 22 24 C 25 38, 24 58, 28 69 C 31.5 78, 44 81, 55 77.5 C 65 74, 68.5 63, 67.5 48 C 66.5 34.5, 60 27.5, 51 27.5 C 43.5 27.5, 39.5 33.5, 39.5 44 L 39.5 63 C 39.5 69.5, 47 71.5, 53.5 68.5 C 58.5 66, 60 58, 60 47.5"
        stroke="url(#euphBrassTube)"
        stroke-width="4.8"
        stroke-linecap="round"
        stroke-linejoin="round"
      />

      <!-- Rose-Copper Inner Compensating Slide Loop -->
      <path
        d="M 44.5 39 L 44.5 59.5 C 44.5 64, 51.5 64, 52.5 59.5 L 52.5 40.5"
        stroke="var(--euphonium-copper)"
        stroke-width="2.7"
        stroke-linecap="round"
      />
      <!-- Horizontal structural brace -->
      <line x1="33.5" y1="49" x2="66" y2="49" stroke="var(--brass-gold)" stroke-width="1.5" />

      <!-- Wide Upright Euphonium Bell Cone & Spun-Brass Rim -->
      <path
        d="M 15.5 21.5 C 21 29.5, 23 41, 25 55.5 L 34.5 55.5 C 34.5 41, 37.5 29.5, 44.5 21.5 Z"
        fill="url(#euphBellCone)"
        stroke="url(#euphBrassTube)"
        stroke-width="2.5"
        stroke-linejoin="round"
      />
      <ellipse
        cx="30"
        cy="21"
        rx="15.2"
        ry="4.6"
        fill="var(--bg-card)"
        stroke="var(--brass-gold)"
        stroke-width="2.6"
      />
      <ellipse cx="30" cy="21.2" rx="11.4" ry="2.7" fill="url(#euphBellThroat)" />

      <!-- Mouthpiece Receiver & Leadpipe -->
      <path
        d="M 67 42 C 72.5 39, 75.5 34.5, 76.5 29.5"
        stroke="var(--ink-primary)"
        stroke-opacity="0.72"
        stroke-width="2.2"
        stroke-linecap="round"
      />
      <path d="M 74.5 27.8 L 79 25.6 L 80.2 28.8 L 75.8 30.6 Z" fill="var(--brass-gold)" />

      <!-- 3 Top Action Piston Casings (CPU0, CPU1, CPU2) -->
      <rect x="42" y="39" width="4.6" height="15" rx="1.6" class="valve-casing" />
      <rect x="48.5" y="39" width="4.6" height="15" rx="1.6" class="valve-casing" />
      <rect x="55" y="39" width="4.6" height="15" rx="1.6" class="valve-casing" />

      <!-- Piston 1 (CPU0) -->
      <g class="piston-group" :style="{ transform: `translateY(${pistonOffsets[0]}px)` }">
        <line x1="44.3" y1="31.5" x2="44.3" y2="39" stroke="var(--ink-primary)" stroke-width="2" />
        <ellipse cx="44.3" cy="31" rx="3" ry="1.8" class="pearl-cap" />
      </g>

      <!-- Piston 2 (CPU1) -->
      <g class="piston-group" :style="{ transform: `translateY(${pistonOffsets[1]}px)` }">
        <line x1="50.8" y1="31.5" x2="50.8" y2="39" stroke="var(--ink-primary)" stroke-width="2" />
        <ellipse cx="50.8" cy="31" rx="3" ry="1.8" class="pearl-cap" />
      </g>

      <!-- Piston 3 (CPU2) -->
      <g class="piston-group" :style="{ transform: `translateY(${pistonOffsets[2]}px)` }">
        <line x1="57.3" y1="31.5" x2="57.3" y2="39" stroke="var(--ink-primary)" stroke-width="2" />
        <ellipse cx="57.3" cy="31" rx="3" ry="1.8" class="pearl-cap" />
      </g>

      <!-- 4th Side Compensating Piston (CPU3 — signature Willson TA2900BS side valve!) -->
      <rect x="64.5" y="53.5" width="8.2" height="4.6" rx="1.5" class="valve-casing" />
      <g class="piston-group" :style="{ transform: `translateX(${-pistonOffsets[3] * 0.82}px)` }">
        <line x1="72.7" y1="55.8" x2="78.2" y2="55.8" stroke="var(--ink-primary)" stroke-width="2" />
        <ellipse cx="78.8" cy="55.8" rx="1.8" ry="3" class="pearl-cap" />
      </g>

      <!-- Floating Vector Eighth Note on Chord Click -->
      <g v-if="manualChord" :key="`note-${chordSeq}`" class="floating-note">
        <ellipse cx="26" cy="11" rx="3" ry="2.2" transform="rotate(-20 26 11)" fill="var(--brass-gold)" />
        <path d="M 28.5 10.5 L 28.5 2.5 C 31.5 3.5, 33 5.2, 32.8 7.5" stroke="var(--brass-gold)" stroke-width="1.7" stroke-linecap="round" />
      </g>
    </svg>
  </button>
</template>

<style scoped>
.euphonium-emblem {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 68px;
  height: 68px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  flex-shrink: 0;
  transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}

.euphonium-compact {
  width: 38px;
  height: 38px;
}

.euphonium-emblem:hover {
  transform: scale(1.05);
}

.euphonium-emblem:active,
.euphonium-chord {
  transform: scale(0.96);
}

.euphonium-svg {
  width: 100%;
  height: 100%;
  overflow: visible;
}

.medallion-bg {
  fill: var(--bg-well);
  stroke: var(--brass-gold);
  stroke-width: 2.1;
}

.medallion-ring {
  stroke: var(--brass-gold);
  stroke-opacity: 0.55;
  stroke-width: 1.1;
}

.valve-casing {
  fill: var(--bg-card);
  stroke: var(--brass-ink);
  stroke-width: 1.55;
}

.pearl-cap {
  fill: var(--bg-card-elevated);
  stroke: var(--brass-ink);
  stroke-width: 1.5;
}

.piston-group {
  transition: transform 0.26s cubic-bezier(0.22, 1, 0.36, 1);
}

.sound-arc {
  opacity: 0.36;
  transition: opacity 0.35s ease;
}

.euphonium-live .sound-arc-1 {
  animation: bellPulse 2.3s ease-in-out infinite;
}

.euphonium-live .sound-arc-2 {
  animation: bellPulse 2.3s ease-in-out 0.45s infinite;
}

.chord-ripple-ring {
  stroke: var(--brass-gold);
  stroke-width: 2;
  fill: none;
  animation: chordRipple 0.55s ease-out forwards;
}

.floating-note {
  animation: noteRise 0.55s ease-out forwards;
}

@keyframes chordRipple {
  0% {
    opacity: 0.95;
    transform: scale(0.8);
    transform-origin: 30px 21px;
  }
  100% {
    opacity: 0;
    transform: scale(1.65);
    transform-origin: 30px 21px;
  }
}

@keyframes noteRise {
  0% {
    opacity: 1;
    transform: translateY(4px);
  }
  100% {
    opacity: 0;
    transform: translateY(-9px);
  }
}

@keyframes bellPulse {
  0%,
  100% {
    opacity: 0.25;
  }
  50% {
    opacity: 0.85;
  }
}
</style>
