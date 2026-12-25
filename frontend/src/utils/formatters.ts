const GIB = 1024 ** 3
const MIB = 1024 ** 2
const KIB = 1024
const TB_DEC = 1000 ** 4
const GB_DEC = 1000 ** 3

export function formatBytes(bytes: number | null | undefined, decimals = 2): string {
  if (bytes == null || !Number.isFinite(bytes) || bytes < 0) return '--'
  if (bytes === 0) return '0 B'
  if (bytes >= GIB * 1024) return `${(bytes / (GIB * 1024)).toFixed(decimals)} TiB`
  if (bytes >= GIB) return `${(bytes / GIB).toFixed(decimals)} GiB`
  if (bytes >= MIB) return `${(bytes / MIB).toFixed(bytes >= 100 * MIB ? 1 : decimals)} MiB`
  if (bytes >= KIB) return `${(bytes / KIB).toFixed(1)} KiB`
  return `${Math.round(bytes)} B`
}

export function formatDecimalStorage(bytes: number | null | undefined, decimals = 2): string {
  if (bytes == null || !Number.isFinite(bytes) || bytes < 0) return '--'
  if (bytes >= TB_DEC) return `${(bytes / TB_DEC).toFixed(decimals)} TB`
  if (bytes >= GB_DEC) return `${(bytes / GB_DEC).toFixed(1)} GB`
  return formatBytes(bytes, 1)
}

export function formatRate(bps: number | null | undefined): string {
  if (bps == null || !Number.isFinite(bps) || bps < 0) return '--'
  if (bps < 100) return '0.0 KB/s'
  if (bps >= MIB) {
    const mbs = bps / MIB
    return `${mbs >= 100 ? mbs.toFixed(1) : mbs.toFixed(2)} MB/s`
  }
  const kbs = bps / KIB
  return `${kbs >= 100 ? kbs.toFixed(0) : kbs.toFixed(1)} KB/s`
}

export function formatCompactAxisRate(bps: number | null | undefined): string {
  if (bps == null || !Number.isFinite(bps) || bps <= 0) return '0'
  if (bps >= MIB) {
    const mbs = bps / MIB
    return `${mbs >= 10 ? mbs.toFixed(0) : mbs.toFixed(1)} MB/s`
  }
  const kbs = bps / KIB
  if (kbs < 1) return '0'
  return `${kbs >= 10 ? kbs.toFixed(0) : kbs.toFixed(1)} KB/s`
}

export function formatSuperCompactRate(bps: number | null | undefined): string {
  if (bps == null || !Number.isFinite(bps) || bps < 100) return '0K'
  if (bps >= MIB) {
    const mbs = bps / MIB
    return `${mbs >= 10 ? mbs.toFixed(0) : mbs.toFixed(1)}M`
  }
  const kbs = bps / KIB
  return `${kbs >= 10 ? kbs.toFixed(0) : kbs.toFixed(1)}K`
}

export function formatTemp(tempC: number | null | undefined, digits = 1): string {
  if (tempC == null || !Number.isFinite(tempC)) return '--'
  return `${tempC.toFixed(digits)}°C`
}

export function formatPct(pct: number | null | undefined, digits = 1): string {
  if (pct == null || !Number.isFinite(pct)) return '--'
  return `${pct.toFixed(digits)}%`
}

export function formatVolts(volts: number | null | undefined, digits = 2): string {
  if (volts == null || !Number.isFinite(volts)) return '--'
  return `${volts.toFixed(digits)}V`
}

export function formatWatts(watts: number | null | undefined, digits = 1): string {
  if (watts == null || !Number.isFinite(watts)) return '--'
  return `${watts.toFixed(digits)}W`
}

export function formatUptime(sec: number | null | undefined): string {
  if (sec == null || !Number.isFinite(sec) || sec < 0) return '--'
  const total = Math.floor(sec)
  const days = Math.floor(total / 86400)
  const hours = Math.floor((total % 86400) / 3600)
  const mins = Math.floor((total % 3600) / 60)
  if (days > 0) return `${days}d ${hours}h ${mins}m`
  if (hours > 0) return `${hours}h ${mins}m`
  const secs = total % 60
  return `${mins}m ${secs}s`
}

export function formatUptimeCompact(sec: number | null | undefined): string {
  if (sec == null || !Number.isFinite(sec) || sec < 0) return '--'
  const total = Math.floor(sec)
  const days = Math.floor(total / 86400)
  const hours = Math.floor((total % 86400) / 3600)
  const mins = Math.floor((total % 3600) / 60)
  if (days > 0) return `${days}d ${hours}h`
  if (hours > 0) return `${hours}h ${mins}m`
  const secs = total % 60
  return `${mins}m ${secs}s`
}

export function formatTimeAxis(tsSec: number, range: string): string {
  if (!Number.isFinite(tsSec)) return '--'
  const d = new Date(tsSec * 1000)
  const hh = String(d.getHours()).padStart(2, '0')
  const mm = String(d.getMinutes()).padStart(2, '0')
  const ss = String(d.getSeconds()).padStart(2, '0')
  if (range === '24h' || range === '72h') {
    const mo = String(d.getMonth() + 1).padStart(2, '0')
    const day = String(d.getDate()).padStart(2, '0')
    return `${mo}/${day} ${hh}:${mm}`
  }
  if (range === '5m' || range === '15m') {
    return `${hh}:${mm}:${ss}`
  }
  return `${hh}:${mm}`
}

export function formatDateTimeFull(tsSec: number): string {
  if (!Number.isFinite(tsSec)) return '--'
  const d = new Date(tsSec * 1000)
  const mo = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  const hh = String(d.getHours()).padStart(2, '0')
  const mm = String(d.getMinutes()).padStart(2, '0')
  const ss = String(d.getSeconds()).padStart(2, '0')
  return `${mo}-${day} ${hh}:${mm}:${ss}`
}

export function formatDateTimeCompact(tsSec: number): string {
  if (!Number.isFinite(tsSec)) return '--'
  const d = new Date(tsSec * 1000)
  const mo = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  const hh = String(d.getHours()).padStart(2, '0')
  const mm = String(d.getMinutes()).padStart(2, '0')
  return `${mo}-${day} ${hh}:${mm}`
}

export type ToneGrade = 'cool' | 'matcha' | 'warm' | 'crimson'

export function classifyTempTone(tempC: number | null | undefined, isNvme = false): ToneGrade {
  if (tempC == null || !Number.isFinite(tempC)) return 'matcha'
  const warnAt = isNvme ? 60 : 62
  const critAt = isNvme ? 69 : 72
  if (tempC >= critAt) return 'crimson'
  if (tempC >= warnAt) return 'warm'
  if (tempC < 38) return 'cool'
  return 'matcha'
}

export interface DynamicDescriptor {
  mark: string
  italian: string
  zhJp: string
  tone: ToneGrade
}

export function describeDynamicMark(markRaw: string | null | undefined, dutyPct = 0): DynamicDescriptor {
  const m = (markRaw || '').toLowerCase()
  if (m === 'tacet' || dutyPct <= 0.5) {
    return { mark: 'Tacet', italian: 'Silenzio', zhJp: '休止静音', tone: 'cool' }
  }
  if (m === 'pp' || dutyPct <= 25) {
    return { mark: 'pp', italian: 'Pianissimo', zhJp: '極弱息 · 静寂微風', tone: 'matcha' }
  }
  if (m === 'p' || dutyPct <= 40) {
    return { mark: 'p', italian: 'Piano', zhJp: '軽柔息 · 室内弱奏', tone: 'matcha' }
  }
  if (m === 'mp' || dutyPct <= 55) {
    return { mark: 'mp', italian: 'Mezzo-piano', zhJp: '中弱息 · 安定巡航', tone: 'matcha' }
  }
  if (m === 'mf' || dutyPct <= 70) {
    return { mark: 'mf', italian: 'Mezzo-forte', zhJp: '中強息 · 合奏支え', tone: 'warm' }
  }
  if (m === 'f' || dutyPct <= 85) {
    return { mark: 'f', italian: 'Forte', zhJp: '強奏風圧 · 高負荷冷却', tone: 'warm' }
  }
  return { mark: 'ff', italian: 'Fortissimo', zhJp: '全力強奏 · 最大排熱', tone: 'crimson' }
}
