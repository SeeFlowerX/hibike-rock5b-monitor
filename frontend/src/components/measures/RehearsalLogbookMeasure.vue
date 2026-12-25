<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import type { HibikeLocale, RehearsalEvent } from '@/types/telemetry'
import { HIBIKE_MESSAGES, localizeRehearsalEvent } from '@/i18n/locales'
import { formatDateTimeCompact, formatDateTimeFull } from '@/utils/formatters'
import ScoreFrameCard from '@/components/layout/ScoreFrameCard.vue'

interface Props {
  events: readonly RehearsalEvent[]
  locale: HibikeLocale
}

const props = defineProps<Props>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].logbook)

const filterWarnOnly = shallowRef(false)

const visibleEvents = computed(() => {
  const list = filterWarnOnly.value
    ? props.events.filter((e) => e.level === 'warn' || e.level === 'crit')
    : props.events
  return list.slice(0, 20)
})

const warnCritCount = computed(
  () => props.events.filter((e) => e.level === 'warn' || e.level === 'crit').length,
)

function levelMeta(level: string): { symbol: string; cls: string } {
  if (level === 'crit') return { symbol: '♯♯', cls: 'lvl-crit' }
  if (level === 'warn') return { symbol: '♯', cls: 'lvl-warn' }
  return { symbol: '♪', cls: 'lvl-info' }
}
</script>

<template>
  <ScoreFrameCard
    measure-no="09"
    :title="t.title"
    accent="copper"
  >
    <template #actions>
      <div class="log-filter-pills">
        <button
          type="button"
          :class="['log-tab', 'tabular-nums', { 'log-tab-active': !filterWarnOnly }]"
          @click="filterWarnOnly = false"
        >
          {{ t.tabAll(events.length) }}
        </button>
        <button
          type="button"
          :class="['log-tab', 'tabular-nums', { 'log-tab-active': filterWarnOnly }]"
          @click="filterWarnOnly = true"
        >
          {{ t.tabWarn(warnCritCount) }}
        </button>
      </div>
    </template>

    <!-- Lined Club Rehearsal Notebook (部活日誌) at crisp >= 13.5px typography -->
    <div class="notebook-well">
      <ul v-if="visibleEvents.length > 0" class="log-entries">
        <li
          v-for="ev in visibleEvents"
          :key="ev.id"
          class="log-entry"
        >
          <div class="entry-header">
            <span :class="['level-stamp', levelMeta(ev.level).cls]">
              {{ levelMeta(ev.level).symbol }}
            </span>
            <strong class="entry-title serif-score">
              {{ localizeRehearsalEvent(ev, locale).title }}
            </strong>
            <time class="entry-time tabular-nums" :title="formatDateTimeFull(ev.ts)">
              {{ formatDateTimeCompact(ev.ts) }}
            </time>
          </div>
          <div class="entry-detail tabular-nums">
            {{ localizeRehearsalEvent(ev, locale).detail }}
          </div>
        </li>
      </ul>

      <div v-else class="calm-empty-state">
        <div class="empty-note-glyph serif-score">{{ t.emptyTitle }}</div>
        <p class="empty-desc">
          {{ filterWarnOnly ? t.emptyWarnOnly : t.emptyAll }}
        </p>
      </div>
    </div>
  </ScoreFrameCard>
</template>

<style scoped>
.log-filter-pills {
  display: inline-flex;
  padding: 2px;
  border-radius: var(--radius-pill);
  background: var(--bg-well);
  border: 1px solid var(--border-card);
}

.log-tab {
  min-height: 30px;
  padding: 4px 11px;
  border: 1px solid transparent;
  border-radius: var(--radius-pill);
  background: transparent;
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.log-tab-active {
  background: var(--pill-active-bg);
  border-color: var(--pill-active-border);
  color: var(--pill-active-ink);
}

.notebook-well {
  position: relative;
  flex: 1;
  min-height: 240px;
  max-height: 520px;
  overflow-y: auto;
  padding: 10px 11px 10px 18px;
  border-radius: var(--radius-well);
  background-color: var(--bg-well);
  background-image: repeating-linear-gradient(
    to bottom,
    transparent 0px,
    transparent 29px,
    var(--border-subtle) 29px,
    var(--border-subtle) 30px
  );
  border: 1px solid var(--border-subtle);
}

.notebook-well::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  left: 9px;
  width: 2px;
  background: var(--border-brass);
  opacity: 0.55;
  pointer-events: none;
}

.log-entries {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.log-entry {
  padding: 9px 11px;
  border-radius: 9px;
  background: var(--bg-card);
  border-left: 3px solid var(--brass-gold);
  border-top: 1px solid var(--border-subtle);
  border-right: 1px solid var(--border-subtle);
  border-bottom: 1px solid var(--border-subtle);
}

.entry-header {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 4px;
}

.level-stamp {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 22px;
  padding: 0 5px;
  border-radius: var(--radius-pill);
  font-size: 0.8125rem;
  font-weight: 800;
  flex-shrink: 0;
}

.lvl-info {
  background: var(--uji-matcha-soft);
  color: var(--uji-matcha);
}

.lvl-warn {
  background: var(--amber-rosin-soft);
  color: var(--amber-rosin);
}

.lvl-crit {
  background: var(--sakura-crimson-soft);
  color: var(--sakura-crimson);
}

.entry-title {
  font-size: 0.88rem;
  font-weight: 700;
  color: var(--ink-primary);
  min-width: 0;
}

.entry-time {
  margin-left: auto;
  font-size: 0.8125rem;
  color: var(--ink-secondary);
  white-space: nowrap;
  flex-shrink: 0;
}

.entry-detail {
  font-size: 0.82rem;
  color: var(--ink-secondary);
  line-height: 1.42;
  word-break: break-word;
}

.calm-empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  min-height: 210px;
  padding: 18px;
}

.empty-note-glyph {
  font-size: 1.05rem;
  font-weight: 800;
  color: var(--uji-matcha);
  margin-bottom: 6px;
}

.empty-desc {
  margin: 0;
  font-size: 0.86rem;
  color: var(--ink-secondary);
  max-width: 290px;
}

@media (max-width: 767px) {
  .log-tab {
    min-height: 36px;
    padding: 5px 10px;
    font-size: 0.82rem;
  }

  .notebook-well {
    max-height: 340px;
    padding: 8px 8px 8px 14px;
  }

  .notebook-well::before {
    left: 7px;
  }

  .log-entry {
    padding: 8px 9px;
  }

  .entry-header {
    gap: 5px;
  }

  .entry-title {
    font-size: 0.82rem;
  }
}
</style>
