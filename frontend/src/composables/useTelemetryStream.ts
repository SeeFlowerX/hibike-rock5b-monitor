import { onMounted, onUnmounted, shallowReadonly, shallowRef, watch } from 'vue'
import type { FanControlRequest, FanMetrics, LiveSnapshot, RefreshCadence } from '@/types/telemetry'

export type StreamConnectionState = 'connecting' | 'live' | 'polling' | 'paused' | 'reconnecting' | 'error'

export function useTelemetryStream() {
  const snapshot = shallowRef<LiveSnapshot | null>(null)
  const connectionState = shallowRef<StreamConnectionState>('connecting')
  const cadence = shallowRef<RefreshCadence>('1s')
  const beatTick = shallowRef(0)
  const lastError = shallowRef<string | null>(null)
  const fanBusy = shallowRef(false)
  const fanError = shallowRef<string | null>(null)

  let eventSource: EventSource | null = null
  let pollTimer: number | null = null
  let reconnectTimer: number | null = null
  let lastAcceptedMs = 0
  let unmounted = false

  function cadenceIntervalMs(mode: RefreshCadence): number {
    if (mode === '3s') return 2800
    if (mode === '5s') return 4800
    return 0
  }

  function clearTimers(): void {
    if (pollTimer !== null) {
      window.clearInterval(pollTimer)
      pollTimer = null
    }
    if (reconnectTimer !== null) {
      window.clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
  }

  function closeSse(): void {
    if (eventSource) {
      eventSource.close()
      eventSource = null
    }
  }

  function acceptSnapshot(next: LiveSnapshot, force = false): void {
    const now = Date.now()
    const minGap = cadenceIntervalMs(cadence.value)
    if (!force && minGap > 0 && now - lastAcceptedMs < minGap) {
      return
    }
    lastAcceptedMs = now
    snapshot.value = next
    beatTick.value = (beatTick.value + 1) % 10000
    lastError.value = null
  }

  async function fetchLiveOnce(force = true): Promise<void> {
    try {
      const res = await fetch('/api/live', { cache: 'no-store' })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = (await res.json()) as LiveSnapshot
      acceptSnapshot(data, force)
      if (connectionState.value === 'connecting' || connectionState.value === 'error') {
        connectionState.value = cadence.value === 'paused' ? 'paused' : 'polling'
      }
    } catch (err) {
      lastError.value = err instanceof Error ? err.message : 'Live fetch failed'
      if (!snapshot.value) {
        connectionState.value = 'error'
      }
    }
  }

  function startFallbackPolling(): void {
    if (pollTimer !== null || unmounted || cadence.value === 'paused') return
    const interval = cadence.value === '5s' ? 5000 : 3000
    pollTimer = window.setInterval(() => {
      if (cadence.value !== 'paused') {
        void fetchLiveOnce(true)
      }
    }, interval)
  }

  function connectStream(): void {
    closeSse()
    clearTimers()
    if (unmounted) return

    if (cadence.value === 'paused') {
      connectionState.value = 'paused'
      return
    }

    connectionState.value = snapshot.value ? 'reconnecting' : 'connecting'
    try {
      const es = new EventSource('/api/stream')
      eventSource = es

      const handlePayload = (rawData: string) => {
        try {
          const parsed = JSON.parse(rawData) as LiveSnapshot
          if (parsed && parsed.system && parsed.cpu) {
            connectionState.value = 'live'
            acceptSnapshot(parsed, false)
          }
        } catch {
          // ignore malformed SSE frame
        }
      }

      es.addEventListener('snapshot', (ev: MessageEvent) => {
        if (typeof ev.data === 'string') handlePayload(ev.data)
      })

      es.onmessage = (ev: MessageEvent) => {
        if (typeof ev.data === 'string') handlePayload(ev.data)
      }

      es.onopen = () => {
        connectionState.value = 'live'
        lastError.value = null
      }

      es.onerror = () => {
        closeSse()
        if (unmounted || cadence.value === 'paused') return
        connectionState.value = 'reconnecting'
        startFallbackPolling()
        reconnectTimer = window.setTimeout(() => {
          connectStream()
        }, 3500)
      }
    } catch {
      connectionState.value = 'polling'
      startFallbackPolling()
    }
  }

  function setCadence(next: RefreshCadence): void {
    if (cadence.value === next) return
    cadence.value = next
  }

  watch(cadence, (mode) => {
    lastAcceptedMs = 0
    if (mode === 'paused') {
      closeSse()
      clearTimers()
      connectionState.value = 'paused'
    } else {
      void fetchLiveOnce(true)
      connectStream()
    }
  })

  async function applyFanControl(req: FanControlRequest): Promise<boolean> {
    fanBusy.value = true
    fanError.value = null
    try {
      const res = await fetch('/api/fan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(req),
      })
      if (!res.ok) {
        const text = await res.text()
        throw new Error(text || `HTTP ${res.status}`)
      }
      const data = (await res.json()) as { ok?: boolean; fan?: FanMetrics }
      if (data.fan && snapshot.value) {
        snapshot.value = {
          ...snapshot.value,
          fan: data.fan,
        }
      } else {
        await fetchLiveOnce(true)
      }
      return true
    } catch (err) {
      fanError.value = err instanceof Error ? err.message : 'Fan override failed'
      return false
    } finally {
      fanBusy.value = false
    }
  }

  onMounted(() => {
    void fetchLiveOnce(true)
    connectStream()
  })

  onUnmounted(() => {
    unmounted = true
    closeSse()
    clearTimers()
  })

  return {
    snapshot: shallowReadonly(snapshot),
    connectionState: shallowReadonly(connectionState),
    cadence: shallowReadonly(cadence),
    beatTick: shallowReadonly(beatTick),
    lastError: shallowReadonly(lastError),
    fanBusy: shallowReadonly(fanBusy),
    fanError: shallowReadonly(fanError),
    setCadence,
    refreshNow: () => fetchLiveOnce(true),
    applyFanControl,
  }
}
