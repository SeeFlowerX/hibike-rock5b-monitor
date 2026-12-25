export interface XYSample {
  ts: number
  value: number | null
}

export interface PlotBox {
  left: number
  right: number
  top: number
  bottom: number
}

export interface GapSpan {
  x1: number
  x2: number
  startTs: number
  endTs: number
  durationSec: number
}

export interface SegmentedSeriesGeometry {
  linePaths: string[]
  areaPaths: string[]
  lastPoint: { x: number; y: number; value: number } | null
}

export function mapTsToX(ts: number, minTs: number, maxTs: number, box: PlotBox): number {
  const span = Math.max(1, maxTs - minTs)
  const ratio = Math.min(1, Math.max(0, (ts - minTs) / span))
  return box.left + ratio * (box.right - box.left)
}

export function mapValueToY(val: number, minVal: number, maxVal: number, box: PlotBox): number {
  const span = Math.max(1e-6, maxVal - minVal)
  const ratio = Math.min(1, Math.max(0, (val - minVal) / span))
  return box.bottom - ratio * (box.bottom - box.top)
}

/**
 * Splits a time series into discontinuous SVG line & waterfall-area segments
 * whenever either `value === null` OR `ts - prevTs > gapThresholdSec`,
 * preserving authentic musical rest gaps (Fermata 休止留白) during power-off/reboots.
 */
export function buildSegmentedPaths(
  samples: XYSample[],
  minTs: number,
  maxTs: number,
  minVal: number,
  maxVal: number,
  gapThresholdSec: number,
  box: PlotBox,
): SegmentedSeriesGeometry {
  const segments: Array<Array<{ x: number; y: number; value: number }>> = []
  let current: Array<{ x: number; y: number; value: number }> = []
  let prevTs: number | null = null

  const effectiveGap = Math.max(6, gapThresholdSec || 15)

  for (const s of samples) {
    if (s.value == null || !Number.isFinite(s.value)) {
      if (current.length > 0) {
        segments.push(current)
        current = []
      }
      prevTs = null
      continue
    }

    if (prevTs !== null && s.ts - prevTs > effectiveGap) {
      if (current.length > 0) {
        segments.push(current)
        current = []
      }
    }

    const x = Number(mapTsToX(s.ts, minTs, maxTs, box).toFixed(2))
    const y = Number(mapValueToY(s.value, minVal, maxVal, box).toFixed(2))
    current.push({ x, y, value: s.value })
    prevTs = s.ts
  }

  if (current.length > 0) {
    segments.push(current)
  }

  const linePaths: string[] = []
  const areaPaths: string[] = []
  const baseY = Number(box.bottom.toFixed(2))
  let lastPoint: { x: number; y: number; value: number } | null = null

  for (const seg of segments) {
    if (seg.length === 0) continue
    const lastInSeg = seg[seg.length - 1]
    if (lastInSeg) lastPoint = lastInSeg

    if (seg.length === 1) {
      const p = seg[0]!
      // Draw a tiny 2px note tick so isolated single samples after boot are still visible
      const xL = Math.max(box.left, p.x - 1.2).toFixed(2)
      const xR = Math.min(box.right, p.x + 1.2).toFixed(2)
      linePaths.push(`M ${xL} ${p.y} L ${xR} ${p.y}`)
      areaPaths.push(`M ${xL} ${baseY} L ${xL} ${p.y} L ${xR} ${p.y} L ${xR} ${baseY} Z`)
      continue
    }

    const cmds = seg.map((pt, idx) => `${idx === 0 ? 'M' : 'L'} ${pt.x} ${pt.y}`).join(' ')
    linePaths.push(cmds)

    const first = seg[0]!
    const last = seg[seg.length - 1]!
    areaPaths.push(`${cmds} L ${last.x} ${baseY} L ${first.x} ${baseY} Z`)
  }

  return { linePaths, areaPaths, lastPoint }
}

export function detectFermataGaps(
  timestamps: number[],
  minTs: number,
  maxTs: number,
  gapThresholdSec: number,
  box: PlotBox,
): GapSpan[] {
  const gaps: GapSpan[] = []
  const effectiveGap = Math.max(6, gapThresholdSec || 15)
  for (let i = 1; i < timestamps.length; i++) {
    const prev = timestamps[i - 1]!
    const curr = timestamps[i]!
    const dt = curr - prev
    if (dt > effectiveGap) {
      const x1 = mapTsToX(prev, minTs, maxTs, box)
      const x2 = mapTsToX(curr, minTs, maxTs, box)
      if (x2 - x1 >= 6) {
        gaps.push({
          x1,
          x2,
          startTs: prev,
          endTs: curr,
          durationSec: dt,
        })
      }
    }
  }
  return gaps
}
