import { onMounted, onUnmounted, shallowReadonly, shallowRef, watch } from 'vue'
import type { EventsResponse, HistoryRange, HistoryResponse, RehearsalEvent } from '@/types/telemetry'

export function useHistoryScore() {
  const selectedRange = shallowRef<HistoryRange>('15m')
  const history = shallowRef<HistoryResponse | null>(null)
  const events = shallowRef<RehearsalEvent[]>([])
  const historyLoading = shallowRef(false)
  const historyError = shallowRef<string | null>(null)
  const eventsLoading = shallowRef(false)

  let refreshTimer: number | null = null

  async function loadHistory(range: HistoryRange, signal?: AbortSignal): Promise<void> {
    historyLoading.value = true
    historyError.value = null
    try {
      const res = await fetch(`/api/history?range=${encodeURIComponent(range)}`, {
        cache: 'no-store',
        signal,
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const payload = (await res.json()) as HistoryResponse
      history.value = payload
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return
      historyError.value = err instanceof Error ? err.message : 'History query failed'
    } finally {
      historyLoading.value = false
    }
  }

  async function loadEvents(): Promise<void> {
    eventsLoading.value = true
    try {
      const res = await fetch('/api/events?hours=72&limit=100', { cache: 'no-store' })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const payload = (await res.json()) as EventsResponse
      events.value = Array.isArray(payload.events) ? payload.events : []
    } catch {
      // keep existing events on transient glitch
    } finally {
      eventsLoading.value = false
    }
  }

  watch(
    selectedRange,
    (range, _prev, onCleanup) => {
      const controller = new AbortController()
      onCleanup(() => controller.abort())
      void loadHistory(range, controller.signal)
    },
    { immediate: true },
  )

  function setRange(next: HistoryRange): void {
    selectedRange.value = next
  }

  function reloadAll(): void {
    void loadHistory(selectedRange.value)
    void loadEvents()
  }

  onMounted(() => {
    void loadEvents()
    refreshTimer = window.setInterval(() => {
      void loadHistory(selectedRange.value)
      void loadEvents()
    }, 12000)
  })

  onUnmounted(() => {
    if (refreshTimer !== null) {
      window.clearInterval(refreshTimer)
      refreshTimer = null
    }
  })

  return {
    selectedRange: shallowReadonly(selectedRange),
    history: shallowReadonly(history),
    events: shallowReadonly(events),
    historyLoading: shallowReadonly(historyLoading),
    historyError: shallowReadonly(historyError),
    eventsLoading: shallowReadonly(eventsLoading),
    setRange,
    reloadAll,
  }
}
