<script setup lang="ts">
import { computed } from 'vue'

interface Props {
  measureNo: string
  movementTag?: string
  title: string
  accent?: 'brass' | 'copper' | 'ribbon' | 'matcha'
  highlighted?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  movementTag: '',
  accent: 'brass',
  highlighted: false,
})

// Extract compact 2-digit measure number ("Measure 01" -> "01") so header stays strictly 1 single line!
const shortNo = computed(() => {
  const m = props.measureNo.match(/\d+/)
  return m ? m[0] : props.measureNo
})

const cardClasses = computed(() => ({
  'score-card': true,
  [`score-accent-${props.accent}`]: true,
  'score-highlighted': props.highlighted,
}))
</script>

<template>
  <section :class="cardClasses">
    <header class="score-card-header">
      <div class="score-title-line">
        <span class="double-barline" aria-hidden="true"></span>
        <span class="measure-num tabular-nums">{{ shortNo }}</span>
        <h2 class="score-title serif-score">{{ title }}</h2>
      </div>
      <div v-if="$slots.actions" class="score-header-actions">
        <slot name="actions" />
      </div>
    </header>

    <div class="score-card-body">
      <slot />
    </div>
  </section>
</template>

<style scoped>
.score-card {
  position: relative;
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 100%;
  background: var(--bg-card);
  border: 1px solid var(--border-card);
  border-radius: var(--radius-card);
  box-shadow: var(--shadow-card);
  padding: 15px 18px 16px;
  overflow: hidden;
  transition:
    background-color 0.24s ease,
    border-color 0.24s ease,
    box-shadow 0.24s ease;
}

.score-highlighted {
  border-color: var(--border-brass);
}

.score-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: linear-gradient(90deg, var(--brass-gold), transparent 82%);
  opacity: 0.75;
  pointer-events: none;
}

.score-accent-copper::before {
  background: linear-gradient(90deg, var(--euphonium-copper), var(--brass-gold) 45%, transparent 88%);
}

.score-accent-ribbon::before {
  background: linear-gradient(90deg, var(--ribbon-blue-stroke), var(--brass-gold) 52%, transparent 88%);
}

.score-accent-matcha::before {
  background: linear-gradient(90deg, var(--uji-matcha-stroke), var(--brass-gold) 52%, transparent 88%);
}

.score-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: nowrap;
  gap: 10px;
  padding-bottom: 11px;
  margin-bottom: 13px;
  border-bottom: 1px solid var(--border-subtle);
  min-width: 0;
}

.score-title-line {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.double-barline {
  display: inline-block;
  width: 5px;
  height: 15px;
  border-left: 2px solid var(--brass-gold);
  border-right: 1.5px solid var(--brass-gold);
  flex-shrink: 0;
}

.measure-num {
  font-size: 0.85rem;
  font-weight: 800;
  color: var(--brass-ink);
  flex-shrink: 0;
}

.score-title {
  margin: 0;
  font-size: 1.08rem;
  font-weight: 800;
  color: var(--ink-primary);
  line-height: 1.25;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.score-header-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
  max-width: 65%;
}

.score-card-body {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
}

@media (max-width: 767px) {
  .score-card {
    padding: 13px 14px 14px;
    border-radius: 14px;
  }

  .score-title {
    font-size: 0.98rem;
  }
}
</style>
