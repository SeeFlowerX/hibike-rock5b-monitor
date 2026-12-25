<script setup lang="ts">
import type { HibikeTheme } from '@/types/telemetry'

interface Props {
  theme: HibikeTheme
}

defineProps<Props>()
</script>

<template>
  <svg
    class="uji-horizon-svg"
    viewBox="0 0 1200 110"
    preserveAspectRatio="xMidYMax slice"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <!-- Morning Sun Halo (Light) or Daikichiyama Stars & Observatory Glow (Dark) -->
    <g v-if="theme === 'light'" class="morning-sun">
      <circle cx="965" cy="28" r="38" fill="var(--brass-gold)" fill-opacity="0.11" />
      <circle cx="965" cy="28" r="20" fill="var(--brass-gold)" fill-opacity="0.14" />
    </g>
    <g v-else class="night-stars">
      <circle cx="760" cy="20" r="1.4" fill="var(--brass-gold)" fill-opacity="0.7" />
      <circle cx="835" cy="14" r="1.8" fill="var(--ink-primary)" fill-opacity="0.65" />
      <circle cx="910" cy="26" r="1.3" fill="var(--ribbon-blue)" fill-opacity="0.7" />
      <circle cx="1030" cy="16" r="1.7" fill="var(--brass-gold)" fill-opacity="0.8" />
      <circle cx="1120" cy="24" r="1.3" fill="var(--ink-primary)" fill-opacity="0.55" />
    </g>

    <!-- Mt. Daikichiyama (大吉山 / 仏徳山) Ridge & Tiny Observatory Pavilion Silhouette -->
    <path
      d="M 590 110 C 665 86, 735 58, 815 47 C 875 39, 920 53, 985 38 C 1050 23, 1130 44, 1200 62 L 1200 110 Z"
      fill="var(--brass-gold)"
      fill-opacity="0.065"
    />
    <path
      d="M 590 108 C 665 86, 735 58, 815 47 C 875 39, 920 53, 985 38 C 1050 23, 1130 44, 1200 62"
      stroke="var(--brass-gold)"
      stroke-opacity="0.24"
      stroke-width="1.3"
    />
    <!-- Daikichiyama Lookout Pavilion (Episode 8!) -->
    <g stroke="var(--brass-gold)" stroke-opacity="0.36" stroke-width="1.2">
      <path d="M 976 38 L 985 32 L 994 38 Z" fill="var(--brass-gold)" fill-opacity="0.16" />
      <line x1="979" y1="38" x2="979" y2="44" />
      <line x1="991" y1="38" x2="991" y2="44" />
    </g>

    <!-- Flowing 5-Line Uji River Musical Staff Wave -->
    <g stroke="var(--staff-line)" stroke-width="1">
      <path d="M 0 74 Q 320 58, 640 76 T 1200 70" />
      <path d="M 0 80 Q 320 64, 640 82 T 1200 76" />
      <path d="M 0 86 Q 320 70, 640 88 T 1200 82" />
      <path d="M 0 92 Q 320 76, 640 94 T 1200 88" />
      <path d="M 0 98 Q 320 82, 640 100 T 1200 94" />
    </g>

    <!-- Traditional Uji Bridge (宇治橋) Wooden Railing & Giboshi (擬宝珠) Posts -->
    <g stroke="var(--brass-gold)" stroke-opacity="0.22" stroke-width="1.2">
      <line x1="420" y1="88" x2="940" y2="88" />
      <line x1="420" y1="97" x2="940" y2="97" />
      <!-- Giboshi posts -->
      <g v-for="x in [460, 560, 660, 760, 860]" :key="x">
        <rect :x="x - 2.2" y="83" width="4.4" height="22" rx="1" fill="var(--brass-gold)" fill-opacity="0.12" />
        <path
          :d="`M ${x - 3} 82 C ${x - 3} 78, ${x} 75.5, ${x} 75.5 C ${x} 75.5, ${x + 3} 78, ${x + 3} 82 Z`"
          fill="var(--brass-gold)"
          fill-opacity="0.28"
        />
      </g>
    </g>

    <!-- Uji City Glowing Riverbank Lights in Night Observatory Mode -->
    <g v-if="theme === 'dark'" fill="var(--amber-rosin)" fill-opacity="0.52">
      <circle cx="695" cy="96" r="1.6" />
      <circle cx="722" cy="94" r="1.3" />
      <circle cx="748" cy="97" r="1.8" />
      <circle cx="788" cy="95" r="1.4" />
      <circle cx="826" cy="93" r="1.7" />
      <circle cx="885" cy="95" r="1.5" />
      <circle cx="920" cy="92" r="1.4" />
    </g>
  </svg>
</template>

<style scoped>
.uji-horizon-svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
}
</style>
