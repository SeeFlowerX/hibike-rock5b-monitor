<script setup lang="ts">
import { computed } from 'vue'
import type {
  HibikeLocale,
  NetworkInterface,
  NetworkMetrics,
  ServiceEntry,
} from '@/types/telemetry'
import {
  HIBIKE_MESSAGES,
  localizeInterfaceShortTag,
  localizeServiceDisplayName,
} from '@/i18n/locales'
import { formatCompactAxisRate, formatSuperCompactRate } from '@/utils/formatters'
import ScoreFrameCard from '@/components/layout/ScoreFrameCard.vue'

interface Props {
  network: NetworkMetrics | null
  services: readonly ServiceEntry[]
  locale: HibikeLocale
}

const props = defineProps<Props>()

const t = computed(() => HIBIKE_MESSAGES[props.locale].network)

const interfacesList = computed(() => props.network?.interfaces ?? [])
const healthyServicesCount = computed(() => props.services.filter((s) => s.healthy).length)

function cleanIp(ipv4: readonly string[]): string {
  const first = ipv4[0]
  if (!first) return t.value.noIpv4
  return first.split('/')[0] ?? first
}

function getShortTag(iface: NetworkInterface): string {
  return localizeInterfaceShortTag(iface, props.locale)
}

function fmtShortRate(bps: number | null | undefined): string {
  if (bps == null || !Number.isFinite(bps) || bps < 100) return '0 KB/s'
  return formatCompactAxisRate(bps)
}

function fmtRowRate(bps: number | null | undefined): string {
  return formatSuperCompactRate(bps)
}

function fmtSvcMem(mb: number): string {
  if (mb >= 1000) return `${(mb / 1024).toFixed(1)}G`
  return `${mb.toFixed(0)}M`
}
</script>

<template>
  <ScoreFrameCard
    measure-no="07"
    :title="t.title"
    accent="ribbon"
  >
    <template #actions>
      <span class="roster-pill tabular-nums">
        {{ t.daemonHealthy(healthyServicesCount, services.length || 6) }}
      </span>
    </template>

    <!-- Transport vs Tunnel 2-Column Side-by-Side Rate Boxes -->
    <div class="net-totals-pair">
      <div class="net-total-box">
        <span class="total-kind">{{ t.physTransport }}</span>
        <div class="rate-inline tabular-nums">
          <span>↓ <strong>{{ fmtShortRate(network?.transport_rx_bps) }}</strong></span>
          <span class="rate-sep">·</span>
          <span>↑ <strong>{{ fmtShortRate(network?.transport_tx_bps) }}</strong></span>
        </div>
      </div>

      <div class="net-total-box">
        <span class="total-kind">{{ t.tunOverlay }}</span>
        <div class="rate-inline tabular-nums">
          <span>↓ <strong>{{ fmtShortRate(network?.tunnel_rx_bps) }}</strong></span>
          <span class="rate-sep">·</span>
          <span>↑ <strong>{{ fmtShortRate(network?.tunnel_tx_bps) }}</strong></span>
        </div>
      </div>
    </div>

    <!-- Strictly Single-Line Interface Rows on Both PC & Mobile! -->
    <div class="iface-list">
      <div
        v-for="iface in interfacesList"
        :key="iface.name"
        class="iface-line tabular-nums"
      >
        <div class="iface-left">
          <span
            :class="[
              'state-led',
              iface.operstate === 'up' || iface.ipv4.length > 0 ? 'led-up' : 'led-down',
            ]"
          ></span>
          <strong class="iface-name">{{ iface.name }}</strong>
          <span :class="['kind-tag', iface.kind === 'tunnel' ? 'tag-tun' : 'tag-phys']">
            {{ getShortTag(iface) }}
          </span>
          <span class="iface-ip">{{ cleanIp(iface.ipv4) }}</span>
        </div>

        <div class="iface-rates">
          <span>↓{{ fmtRowRate(iface.rx_bps) }}</span>
          <span>↑{{ fmtRowRate(iface.tx_bps) }}</span>
        </div>
      </div>
    </div>

    <!-- Crisp Single-Line 6 Systemd Daemons Grid (Zero qBittorrent truncation!) -->
    <div class="services-grid">
      <div
        v-for="svc in services"
        :key="svc.unit"
        :class="['svc-chip', 'tabular-nums', { 'svc-unhealthy': !svc.healthy }]"
      >
        <span :class="['state-led', svc.healthy ? 'led-up' : 'led-err']"></span>
        <strong class="svc-name">{{ localizeServiceDisplayName(svc) }}</strong>
        <span v-if="svc.memory_mb != null" class="svc-mem">
          {{ fmtSvcMem(svc.memory_mb) }}
        </span>
      </div>
    </div>
  </ScoreFrameCard>
</template>

<style scoped>
.roster-pill {
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  background: var(--uji-matcha-soft);
  color: var(--uji-matcha);
  font-size: 0.8125rem;
  font-weight: 700;
  white-space: nowrap;
}

.net-totals-pair {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 11px;
}

.net-total-box {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 10px 11px;
  border-radius: var(--radius-well);
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  min-width: 0;
}

.total-kind {
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--ink-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rate-inline {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 3px 7px;
  font-size: 0.84rem;
  color: var(--ink-secondary);
}

.rate-inline strong {
  color: var(--ink-primary);
  font-size: 0.92rem;
}

.rate-sep {
  opacity: 0.45;
}

.iface-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-bottom: 11px;
}

.iface-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: nowrap;
  gap: 6px;
  padding: 9px 11px;
  border-radius: 9px;
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  font-size: 0.83rem;
}

.iface-left {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
}

.state-led {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.led-up {
  background: var(--uji-matcha-stroke);
}

.led-down {
  background: var(--ink-secondary);
  opacity: 0.45;
}

.led-err {
  background: var(--sakura-crimson);
}

.iface-name {
  color: var(--ink-primary);
  font-weight: 700;
}

.kind-tag {
  padding: 1px 6px;
  border-radius: 5px;
  font-size: 0.8125rem;
  font-weight: 700;
  flex-shrink: 0;
}

.tag-phys {
  background: var(--ribbon-blue-soft);
  color: var(--ribbon-blue);
}

.tag-tun {
  background: var(--brass-gold-soft);
  color: var(--brass-ink);
}

.iface-ip {
  color: var(--ink-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
}

.iface-rates {
  display: flex;
  gap: 7px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
  flex-shrink: 0;
}

.services-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 7px;
  margin-top: auto;
}

.svc-chip {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 9px 10px;
  border-radius: 9px;
  background: var(--bg-well);
  border: 1px solid var(--border-subtle);
  font-size: 0.83rem;
  min-width: 0;
}

.svc-unhealthy {
  border-color: var(--sakura-crimson);
  background: var(--sakura-crimson-soft);
}

.svc-name {
  color: var(--ink-primary);
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.svc-mem {
  margin-left: auto;
  color: var(--ink-secondary);
  font-size: 0.8125rem;
  font-weight: 600;
  flex-shrink: 0;
}

@media (max-width: 520px) {
  .kind-tag,
  .rate-sep {
    display: none;
  }

  .rate-inline {
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
  }

  .iface-line {
    padding: 8px 8px;
    gap: 5px;
    font-size: 0.8125rem;
  }

  .iface-left {
    gap: 5px;
  }

  .iface-rates {
    gap: 5px;
  }

  .services-grid {
    gap: 6px;
  }

  .svc-chip {
    padding: 7px 6px;
    gap: 4px;
    font-size: 0.8125rem;
  }

  .svc-chip .state-led {
    width: 6px;
    height: 6px;
  }
}
</style>
