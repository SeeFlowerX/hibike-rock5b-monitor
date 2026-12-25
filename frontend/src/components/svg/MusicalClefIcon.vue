<script setup lang="ts">
interface Props {
  kind: 'treble' | 'bass' | 'tacet' | 'fermata'
  size?: number
}

withDefaults(defineProps<Props>(), {
  size: 22,
})
</script>

<template>
  <!-- Treble Clef (G-Clef) — pure SVG paths so headless Linux/mobile never renders missing glyph boxes -->
  <svg
    v-if="kind === 'treble'"
    class="musical-icon"
    :width="size"
    :height="size * 1.45"
    viewBox="0 0 24 36"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <path
      d="M 13.5 31.5 C 13.5 33.8, 10.2 34.5, 8.8 32.8 C 7.8 31.6, 8.8 29.8, 10.4 30.2 C 11.4 30.5, 11.6 31.8, 10.6 32.3 M 13.5 31.5 L 11.8 5.2 C 11.6 2.5, 15.2 2.2, 16.2 5.2 C 17.2 8.2, 14.5 11.8, 10.2 15.2 C 5.8 18.6, 4.8 22.8, 7.6 25.8 C 10.4 28.8, 16.8 28.2, 18.4 23.8 C 19.8 19.8, 16.5 16.2, 12.6 17.2 C 9.5 18.0, 8.8 21.4, 11.2 23.2 C 12.6 24.2, 14.6 23.8, 15.2 22.4"
      stroke="currentColor"
      stroke-width="1.85"
      stroke-linecap="round"
      stroke-linejoin="round"
    />
  </svg>

  <!-- Bass Clef (F-Clef) -->
  <svg
    v-else-if="kind === 'bass'"
    class="musical-icon"
    :width="size"
    :height="size * 1.15"
    viewBox="0 0 24 28"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <circle cx="7.5" cy="10.2" r="2.3" fill="currentColor" />
    <path
      d="M 7.5 10.2 C 6.2 5.5, 12.5 3.5, 15.6 6.8 C 18.6 10.0, 16.5 17.2, 6.8 23.2"
      stroke="currentColor"
      stroke-width="2.1"
      stroke-linecap="round"
    />
    <circle cx="20.2" cy="7.6" r="1.55" fill="currentColor" />
    <circle cx="20.2" cy="13.2" r="1.55" fill="currentColor" />
  </svg>

  <!-- Quarter Rest (Tacet / 休止符) -->
  <svg
    v-else-if="kind === 'tacet'"
    class="musical-icon"
    :width="size * 0.78"
    :height="size * 1.25"
    viewBox="0 0 18 28"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <path
      d="M 7.2 3.2 L 12.4 9.2 L 7.6 14.2 L 12.6 19.6 C 9.2 19.2, 6.4 21.4, 7.8 24.8"
      stroke="currentColor"
      stroke-width="2.2"
      stroke-linecap="round"
      stroke-linejoin="round"
    />
  </svg>

  <!-- Fermata (延長・休止留白記号) -->
  <svg
    v-else
    class="musical-icon"
    :width="size"
    :height="size * 0.75"
    viewBox="0 0 24 18"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <path
      d="M 3 14.5 C 4.5 5.5, 19.5 5.5, 21 14.5"
      stroke="currentColor"
      stroke-width="1.9"
      stroke-linecap="round"
    />
    <circle cx="12" cy="13.2" r="2.1" fill="currentColor" />
  </svg>
</template>

<style scoped>
.musical-icon {
  display: inline-block;
  vertical-align: middle;
  flex-shrink: 0;
}
</style>
