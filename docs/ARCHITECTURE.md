# 系统架构与 Linux 6.18 主线硬件遥测规范

本文档介绍 `hibike-rock5b-monitor` 的前后端架构选型、Linux 6.18 主线内核 `sysfs` / `procfs` 采集规范、SQLite WAL 多级预聚合存储设计以及 HTTP / SSE 接口契约。

---

## 1. 核心架构与设计准则

1. **零第三方 pip 依赖与超低资源占用**：
   - 后端基于 Python 标准库 `asyncio` + `sqlite3`（WAL 模式）与系统内置包 `psutil` 构建，直接通过 `python3 -m backend.main` 启动，无需在单板机上安装庞大的 Web 框架或编译二进制扩展。
   - 采用多周期分层采样架构（1 秒快周期、5 秒中周期、15 秒慢属性缓存、60 秒 NVMe SMART 异步轮询），结合单次 JSON 预序列化广播至所有 SSE 客户端，在 RK3588 上日常单核 CPU 占用 `< 0.5%`，常驻私有内存 `< 25 MB`。
2. **NVMe 管理队列与寿命保护**：
   - `nvme smart-log` 严格由后台独立协程以 `≥ 60 秒` 间隔异步缓存刷新，绝不在每次 HTTP 请求或 1 秒定时循环中同步唤醒 NVMe 管理队列。
   - 1 秒级实时 NVMe 温度完全读取自 `/run/smart-fan-status.json` 或内核内存态 `hwmon` 接口。
3. **闪存与内存盘空间保护**：
   - Armbian 等发行版默认将 `/var/log` 挂载于容量仅约 `50 MB` 的 `zram` 内存盘上。因此，72 小时时序数据库默认存储于根文件系统 `/var/lib/hibike-monitor/telemetry.db`，且服务端仅在启动、停止或异常时输出精简日志，不向 `journald` 打印每秒采样记录。
4. **隐私保护与环境解耦**：
   - NVMe 物理序列号在采集入口处即完成脱敏（仅返回掩码字符串 `"************"`），不会通过任何 API 暴露真实硬件序列号。
   - 巡检的 `systemd` 服务列表与目标 NVMe 设备均支持通过环境变量（`HIBIKE_SERVICES`、`HIBIKE_NVME_DEVICE`）自定义；未显式配置服务列表时，自动探测系统已安装的通用基础服务。

---

## 2. Linux 6.18 主线内核硬件采集映射

### 2.1 系统身份、电源编成与 8 核大小核 CPU (`cpu0..7`)

| 指标项 | 内核 / 系统数据源 | 解析说明 |
|---|---|---|
| 板型名称 | `/proc/device-tree/model` | 去除末尾 `\x00`，默认回退 `"Radxa ROCK 5B"` |
| 系统与发行版 | `/etc/armbian-release`、`/etc/os-release`、`os.uname()` | 提取内核版本、架构（`aarch64`）与发行版版本号 |
| 运行时长与系统负载 | `/proc/uptime`、`/proc/loadavg` | 秒级运行时间、`1m / 5m / 15m` 平均负载、活跃线程数与总进程数 |
| 5V C2C 省电模式标志 | `/run/rock5b-5v-c2c-mode`、`/proc/cmdline`、`/sys/module/pcie_aspm/parameters/policy` | 自动识别 `c2c_quartet`（4 核省电四重奏）、`c2c_octet_capped`（限频八重奏）与 `full_octet`（60W PD 满编八重奏） |
| Type-C 输入电压 (`VIN`) | `/sys/bus/iio/devices/iio:device0/in_voltage6_raw`、`in_voltage_scale` | ROCK 5B 原理图 `SARADC_VIN6_dcin` 经 `100kΩ / 8.2kΩ`（`13.195×`）分压接入 `SARADC_IN6`；每秒持久句柄 4 次过采样去极值中位均值换算实时电压（`0 ~ 23.75V`），在非 ROCK 5B 主机上自动优雅降级为 `null` |
| 供电来源识别与压降守卫 | `VIN` + `/sys/class/udc/fc000000.usb/state` | 联合电压档位（`5V / 9V / 12V / 15V / 20V`）与 UDC `configured` 状态，自动判定 `usb_host_5v`（主机 C2C 5V）、`adapter_5v`（5V 独立电源）与 `adapter_hv`（PD 高压快充）；追踪会话最低电压并在 `< 4.80V` 提示压降预警、`< 4.75V` 写入冷却去重告警日志 |
| 零总线开销功耗估算 | `/proc/device-tree/opp-table-*`、`dynamic-power-coefficient` | 启动时一次性读取设备树大小核与 GPU 的硅片动态功耗系数及 OPP 电压频点表，运行期纯内存计算整板估算功耗 `est_power_w`（明确标注为软件估算值，绝不轮询未缓存的 PMIC I2C 寄存器） |
| 大小核使用率与频率 | `/proc/stat`、`/sys/devices/system/cpu/cpu{0..7}/cpufreq/*` | `cpu0..3` 为 Cortex-A55（伴奏声部），`cpu4..7` 为 Cortex-A76（主奏声部） |

**离线核心（Offline Cores）安全处理规则**：
当设备处于 5V C2C 省电模式（如 `maxcpus=4`）时，`cpu4..7` 的 `online` 为 `0`，此时 `/proc/stat` 会完全省略 `cpu4..7` 行，且对应 `cpufreq` 目录不存在。采集器固定遍历 `0..7` 八个核心槽位：当检测到核心离线时，返回 `online: false`、`usage_pct: null`、`cur_mhz: null`、`governor: "offline"`，并清除该核心的历史计数基线；当核心重新上线时，首帧平稳归零建立新基线，避免产生除零错误或 `100%` 尖峰毛刺。

### 2.2 主线 `Panthor` Mali-G610 GPU 与 `Rocket` 3 核 NPU

- **Mali-G610 GPU（主线 `panthor` 驱动）**：
  - 频率与调速器读取自 `/sys/class/devfreq/fb000000.gpu/{cur_freq,min_freq,max_freq,available_frequencies,governor}`（典型阶梯 `300 ~ 1000 MHz`）。
  - 利用率优先检查 `devfreq/load`；在主线 6.18 无 `load` 节点时，通过 `/sys/devices/platform/fb000000.gpu/power/{runtime_status,runtime_active_time,runtime_suspended_time}` 相邻采样周期活跃毫秒差值比 `Δactive / (Δactive + Δsuspended)` 计算真实占空比。
- **RK3588 3 核 NPU（主线 `rocket` DRM Accel 驱动）**：
  - 检测 `/dev/accel/accel0` 以及三颗核心平台设备 `fdab0000.npu`、`fdac0000.npu`、`fdad0000.npu` 下的 `power/runtime_*` 节点，分别计算单核活跃占空比与三核均值。
  - 时钟频率通过单叶节点 `/sys/kernel/debug/clk/scmi_clk_npu/clk_rate` 以 $O(1)$ 开销读取（避免遍历庞大的 `clk_summary`）。

### 2.3 内存、DDR 频率与 ZRAM 压缩统计

- 从 `/proc/meminfo` 解析 `MemTotal`、`MemAvailable`、`Cached + SReclaimable`、`Buffers`、`Shmem`、`SwapTotal`、`SwapFree`，以 `MemTotal - MemAvailable` 反映真实应用内存压力。
- 从 `/sys/kernel/debug/clk/scmi_clk_ddr/clk_rate` 读取 LPDDR4X 实时时钟频率（如 `2112 MHz`）。
- 扫描 `/sys/block/zram*`，跳过 `disksize == 0` 的未启用设备，结合 `/proc/swaps` 与 `/proc/mounts` 自动标注用途（如 `swap` 或 `/var/log`），并从 `comp_algorithm` 与 `mm_stat` 计算实时压缩率。

### 2.4 双温域传感器矩阵与 `smart-fan` 联动控制

- **7 路 SoC 温区**：读取 `/sys/class/thermal/thermal_zone*`（涵盖 `package`、`bigcore0`、`bigcore2`、`littlecore`、`center`、`gpu`、`npu`）。
- **动态 `hwmon` 发现**：按 `/sys/class/hwmon/hwmon*/name` 动态匹配 `nvme`（读取 `Composite` 及各主控/颗粒温度通道）、`r8169*`（板载 2.5GbE 网卡 PHY 温度）与 `pwmfan`（风扇 PWM 值），不硬编码 `hwmon` 编号。
- **`smart-fan` 状态直读与手动覆盖桥**：
  - 若 `/run/smart-fan-status.json` 存在且时间戳新鲜（`≤ 10s`），直接读取双温域等效温度 `effective_c`、升温斜率 `dt_c_per_s` 与当前占空比 `duty_pct`。
  - 调用 `POST /api/fan` 设定手动模式时，向 `/tmp/pwm-fan-override.json` 原子写入 `{"mode": "manual", "duty_percent": <0..100>, "until_epoch": <unix_ts>}`（`ttl_sec` 限制在 `30..600` 秒；当 `effective_c ≥ 68.0°C` 时自动强制 `duty_percent ≥ 40`）；切换回 `auto` 时移除覆盖文件，即可在 1 秒内平滑交还自动温控曲线。

### 2.5 双层网络分类与防重复计数规则

- **物理传输接口（`kind: "transport"`）**：包括 `usb0`（USB-C C2C 网卡）、`enP4p65s0` / `eth*`（有线网卡）、`wl*` / `wlan*`（无线网卡）。
- **虚拟隧道/叠加接口（`kind: "tunnel"`）**：包括 `tailscale*`、`tun*`、`tap*`、`wg*`、`utun*`，以及任何具备 `/sys/class/net/<iface>/tun_flags` 或 `type == 65534`（`ARPHRD_NONE`）的虚拟三层隧道接口。
- **防重复计数原则**：虚拟隧道封装的数据包最终仍经由物理传输网卡收发，因此后端严格分别输出 `transport_rx_bps / transport_tx_bps` 与 `tunnel_rx_bps / tunnel_tx_bps`，绝不将两层速率直接相加。

---

## 3. SQLite WAL 时序存储与三级预聚合模型

数据库默认位于 `/var/lib/hibike-monitor/telemetry.db`，采用**单写连接 + 只读查询连接**的双连接 WAL 架构，写盘操作完全置于工作线程，不阻塞 `asyncio` 事件循环与 SSE 推送。

### 3.1 核心数据表

- **`samples`**：每 `3 秒` 写入一行原始采样记录（72 小时共约 `86,400` 行，磁盘体积约 `14 MB`；升级时通过幂等 `ALTER TABLE` 自动增量扩展可空 `vin_v` 电压列，100% 完整保留既有历史时序数据）。
- **`samples_rollup`（`WITHOUT ROWID`，联合主键 `(step_sec, bucket_ts)`）**：
  - 在每次写入 `samples` 时增量维护 `36s`、`144s`、`432s` 三级预聚合桶（包含加权均值与 `cpu_a76_pct` 在线计数）。
  - 查询 `6h`（步长 `36s`）、`24h`（步长 `144s`）、`72h`（步长 `432s`）历史曲线时，直接对紧凑主键区间扫描 `≤ 601` 行预聚合数据，冷查询耗时 `< 10ms`。
- **`events`**：保存最近 72 小时的部活日志（系统启动、核心在线编成切换、风扇手动调速、高低温告警、NVMe `0E` 增量告警、常驻服务状态变化），内置冷却去重避免重复刷屏。
- **`meta`**：持久化键值元数据（如 `nvme_media_errors_baseline` 初始 `0E` 基线）。

### 3.2 历史查询分档与断档留白契约

| `range` 参数 | 时间窗口 | 聚合步长 (`sample_step_sec`) | 断档判定阈值 (`gap_threshold_sec`) | 返回点数上限 |
|---|---|---|---|---|
| `5m` | 300 秒 | `3`（原始行） | `12` 秒 | ~100 |
| `15m` *(默认)* | 900 秒 | `3`（原始行） | `12` 秒 | ~300 |
| `1h` | 3,600 秒 | `6`（实时分桶） | `20` 秒 | ~600 |
| `6h` | 21,600 秒 | `36`（一级预聚合） | `110` 秒 | ~600 |
| `24h` / `1d` | 86,400 秒 | `144`（二级预聚合） | `440` 秒 | ~600 |
| `72h` / `3d` | 259,200 秒 | `432`（三级预聚合） | `1300` 秒 | ~600 |

当相邻两个采样点的时间戳差值超过 `gap_threshold_sec` 时，后端原样保留时间跳变而不填充伪造零值，前端五线谱引擎据此自动切分折线与面积路径，渲染真实的关机/重启**休止留白（Fermata）**。

---

## 4. `LiveSnapshot` 核心 JSON 结构示例

`GET /api/live` 与 `GET /api/stream`（`event: snapshot`）返回结构一致的实时快照对象（以下为脱敏后的通用示例）：

```json
{
  "ts": 1798166400.12,
  "iso_time": "2026-12-25T12:00:00+08:00",
  "system": {
    "hostname": "rock-5b",
    "model": "Radxa ROCK 5B",
    "kernel": "6.18.65-current-rockchip64",
    "arch": "aarch64",
    "os_pretty": "Armbian 26.11.3 (Ubuntu 26.04)",
    "armbian_version": "26.11.3",
    "uptime_sec": 55790.4,
    "loadavg": [0.47, 0.76, 1.26],
    "procs_running": 2,
    "procs_total": 227
  },
  "power": {
    "profile": "c2c_quartet",
    "label": "5V C2C Safe · 室内四重奏 (4×A55 ≤1.2GHz)",
    "c2c_flag": true,
    "online_cores": 4,
    "total_cores": 8,
    "max_freq_cap_mhz": 1200,
    "pcie_aspm_policy": "powersupersave",
    "cmdline_maxcpus": 4,
    "vin_v": 5.18,
    "vin_min_v": 5.15,
    "vin_max_v": 5.2,
    "vin_sensor": "SARADC_IN6",
    "rail_nominal_v": 5,
    "udc_state": "configured",
    "source_kind": "usb_host_5v",
    "voltage_health": "ok",
    "est_power_w": 3.09,
    "power_is_estimated": true
  },
  "storage": {
    "device": "nvme0n1",
    "model": "NVMe PCIe Gen4 SSD",
    "firmware": "1.0.0",
    "serial": "************",
    "size_bytes": 1024209543168,
    "io": {
      "read_bps": 0.0,
      "write_bps": 4194304.0,
      "read_iops": 0.0,
      "write_iops": 32.0,
      "util_pct": 2.4,
      "boot_read_bytes": 522011648,
      "boot_write_bytes": 23317069824
    },
    "filesystems": [
      {
        "mount": "/",
        "device": "/dev/nvme0n1p1",
        "fstype": "ext4",
        "total_bytes": 998002073600,
        "used_bytes": 27673583616,
        "avail_bytes": 960103817216,
        "use_pct": 2.8
      }
    ],
    "smart": {
      "cached_at_ts": 1798166380.0,
      "age_sec": 20,
      "poll_interval_sec": 60,
      "healthy": true,
      "critical_warning": 0,
      "temperature_c": 35.0,
      "avail_spare_pct": 100,
      "spare_thresh_pct": 10,
      "percent_used": 2,
      "media_errors": 0,
      "media_errors_delta": 0,
      "num_err_log_entries": 0,
      "data_written_bytes": 16475133440000,
      "data_read_bytes": 10163741184000,
      "power_on_hours": 1720,
      "power_cycles": 120,
      "unsafe_shutdowns": 4
    }
  }
}
```
