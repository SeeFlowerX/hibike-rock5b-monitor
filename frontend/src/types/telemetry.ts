export type HibikeTheme = 'light' | 'dark'

export type HibikeLocale = 'zh' | 'ja' | 'en'

export type HistoryRange = '5m' | '15m' | '1h' | '6h' | '24h' | '72h'

export type RefreshCadence = '1s' | '3s' | '5s' | 'paused'

export type MovementFilter = 'all' | 'tuner' | 'ensemble' | 'history' | 'roster'

export interface SystemIdentity {
  hostname: string
  model: string
  kernel: string
  arch: string
  os_pretty: string
  armbian_version: string
  uptime_sec: number
  loadavg: readonly [number, number, number]
  procs_running: number
  procs_total: number
}

export type PowerSourceKind = 'usb_host_5v' | 'adapter_5v' | 'adapter_hv' | 'unknown' | string

export type VoltageHealth = 'ok' | 'droop_warn' | 'unknown' | string

export interface PowerProfile {
  profile: 'c2c_quartet' | 'c2c_octet_capped' | 'full_octet' | string
  label: string
  c2c_flag: boolean
  online_cores: number
  total_cores: number
  max_freq_cap_mhz: number | null
  pcie_aspm_policy: string
  cmdline_maxcpus: number | null
  vin_v?: number | null
  vin_min_v?: number | null
  vin_max_v?: number | null
  vin_sensor?: string | null
  rail_nominal_v?: number | null
  udc_state?: string | null
  source_kind?: PowerSourceKind
  voltage_health?: VoltageHealth
  est_power_w?: number | null
  power_is_estimated?: boolean
}

export interface CpuCore {
  id: number
  part: '2nd_a55' | '1st_a76' | string
  arch: string
  cluster: string
  chair_no: number
  online: boolean
  usage_pct: number | null
  cur_mhz: number | null
  scaling_max_mhz: number | null
  hw_max_mhz: number
  governor: string
  temp_c: number | null
}

export interface CpuMetrics {
  usage_pct: number
  a55_usage_pct: number
  a76_usage_pct: number | null
  online_cores: number
  cores: readonly CpuCore[]
}

export interface GpuMetrics {
  available: boolean
  driver: string
  model: string
  util_pct: number
  util_source: string
  runtime_status: string
  cur_mhz: number
  min_mhz: number
  max_mhz: number
  available_mhz: readonly number[]
  governor: string
  temp_c: number | null
}

export interface NpuCore {
  id: number
  addr: string
  runtime_status: string
  util_pct: number
}

export interface NpuMetrics {
  available: boolean
  driver: string
  device_node: string
  model: string
  util_pct: number
  clock_mhz: number | null
  temp_c: number | null
  cores: readonly NpuCore[]
}

export interface ZramDevice {
  name: string
  mount_or_role: string
  algo: string
  disksize_bytes: number
  orig_data_bytes: number
  compr_data_bytes: number
  mem_used_bytes: number
  ratio: number
}

export interface MemoryMetrics {
  total_bytes: number
  used_bytes: number
  available_bytes: number
  cached_bytes: number
  buffers_bytes: number
  shmem_bytes: number
  usage_pct: number
  cached_pct: number
  ddr_clock_mhz: number | null
  swap_total_bytes: number
  swap_used_bytes: number
  swap_pct: number
  zram: readonly ZramDevice[]
}

export interface ThermalZone {
  zone: string
  type: string
  label: string
  temp_c: number
}

export interface NvmeThermalSensor {
  label: string
  temp_c: number
  max_c: number | null
  crit_c: number | null
}

export interface ThermalMetrics {
  soc_max_c: number
  nvme_max_c: number
  nvme_equiv_c: number
  nvme_offset_c: number
  effective_c: number
  dt_c_per_s: number
  lead_boost_c: number
  board_phy_c: number | null
  soc_zones: readonly ThermalZone[]
  nvme_sensors: readonly NvmeThermalSensor[]
}

export interface FanMetrics {
  available: boolean
  service_active: boolean
  mode: 'auto' | 'manual' | string
  duty_pct: number
  target_duty_pct: number
  pwm: number
  override_remain_sec: number
  dynamic_mark: string
  dynamic_label: string
  curve: readonly (readonly [number, number])[]
  stop_below_c: number
  wake_above_c: number
}

export interface StorageIo {
  read_bps: number
  write_bps: number
  read_iops: number
  write_iops: number
  util_pct: number
  boot_read_bytes: number
  boot_write_bytes: number
}

export interface FilesystemUsage {
  mount: string
  device: string
  fstype: string
  total_bytes: number
  used_bytes: number
  avail_bytes: number
  use_pct: number
}

export interface NvmeSmart {
  cached_at_ts: number
  age_sec: number
  poll_interval_sec: number
  healthy: boolean
  critical_warning: number
  temperature_c: number | null
  avail_spare_pct: number | null
  spare_thresh_pct: number | null
  percent_used: number | null
  media_errors: number
  media_errors_delta: number
  num_err_log_entries: number
  data_written_bytes: number
  data_read_bytes: number
  power_on_hours: number
  power_cycles: number
  unsafe_shutdowns: number
}

export interface StorageMetrics {
  device: string
  model: string
  firmware: string
  serial: string
  size_bytes: number
  io: StorageIo
  filesystems: readonly FilesystemUsage[]
  smart: NvmeSmart
}

export interface NetworkInterface {
  name: string
  kind: 'transport' | 'tunnel' | string
  role_label: string
  operstate: string
  ipv4: readonly string[]
  ipv6: readonly string[]
  mtu: number | null
  speed_mbps: number | null
  rx_bps: number
  tx_bps: number
  rx_total_bytes: number
  tx_total_bytes: number
}

export interface NetworkMetrics {
  transport_rx_bps: number
  transport_tx_bps: number
  tunnel_rx_bps: number
  tunnel_tx_bps: number
  primary_ip: string
  interfaces: readonly NetworkInterface[]
}

export interface ProcessEntry {
  pid: number
  name: string
  user: string
  cpu_pct: number
  cpu_norm_pct: number
  mem_pct: number
  rss_mb: number
  state: string
  cmd: string
}

export interface ProcessesMetrics {
  cached_at_ts: number
  top_cpu: readonly ProcessEntry[]
  top_mem: readonly ProcessEntry[]
}

export interface ServiceEntry {
  unit: string
  short_name: string
  section_label: string
  active_state: string
  sub_state: string
  healthy: boolean
  pid: number | null
  memory_mb: number | null
  note: string | null
}

export interface MottoInfo {
  level: 'harmony' | 'warm' | 'alert' | string
  jp: string
  zh: string
  en?: string
}

export interface LiveSnapshot {
  ts: number
  iso_time?: string
  system: SystemIdentity
  power: PowerProfile
  cpu: CpuMetrics
  gpu: GpuMetrics
  npu: NpuMetrics
  memory: MemoryMetrics
  thermals: ThermalMetrics
  fan: FanMetrics
  storage: StorageMetrics
  network: NetworkMetrics
  processes: ProcessesMetrics
  services: readonly ServiceEntry[]
  motto: MottoInfo
}

export interface HistoryPoint {
  ts: number
  cpu_pct: number
  cpu_a55_pct: number
  cpu_a76_pct: number | null
  load1: number
  gpu_pct: number
  gpu_mhz: number
  npu_pct: number
  mem_pct: number
  soc_temp_c: number
  gpu_temp_c: number
  npu_temp_c: number
  nvme_temp_c: number
  eff_temp_c: number
  fan_pct: number
  net_rx_bps: number
  net_tx_bps: number
  tun_rx_bps: number
  tun_tx_bps: number
  disk_read_bps: number
  disk_write_bps: number
  vin_v?: number | null
}

export interface HistoryResponse {
  range: HistoryRange | string
  start_ts: number
  end_ts: number
  sample_step_sec: number
  gap_threshold_sec: number
  count: number
  points: readonly HistoryPoint[]
}

export interface RehearsalEvent {
  id: number
  ts: number
  level: 'info' | 'warn' | 'crit' | string
  category: 'system' | 'power' | 'thermal' | 'fan' | 'nvme' | 'service' | string
  title: string
  detail: string
}

export interface EventsResponse {
  hours: number
  count: number
  events: readonly RehearsalEvent[]
}

export interface FanControlRequest {
  mode: 'auto' | 'manual'
  duty_pct?: number
  ttl_sec?: number
}
