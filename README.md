# 北宇治高校吹奏楽部 · Radxa ROCK 5B 硬件演奏总谱监控台

[![开源协议](https://img.shields.io/badge/License-MIT-C8963E.svg)](LICENSE)
[![主线内核](https://img.shields.io/badge/Linux-6.18%20Mainline-1B2A4A.svg)](docs/ARCHITECTURE.md)
[![目标平台](https://img.shields.io/badge/Board-Radxa%20ROCK%205B%20%28RK3588%29-287A50.svg)](docs/ARCHITECTURE.md)
[![后端运行时](https://img.shields.io/badge/Backend-Python%20asyncio%20%2B%20SQLite%20WAL-2563A6.svg)](docs/ARCHITECTURE.md)
[![前端框架](https://img.shields.io/badge/Frontend-Vue%203%20%2B%20TypeScript-B86B43.svg)](docs/DESIGN.md)

**`hibike-rock5b-monitor`** 是一套专为 **Radxa ROCK 5B（RK3588）** 主线 Linux 6.18 环境量身打造的超低开销硬件遥测面板、双温域智能风扇控制桥与 72 小时五线谱历史趋势观测系统。

项目视觉与交互设计深度致敬京都动画作品 **《吹响吧！上低音号》（京吹）** —— 摒弃千篇一律的赛博霓虹仪表盘模板，将单板机硬件状态凝练为一份摊开在谱架上的**北宇治定期演奏会总谱**与夹在谱架边缘的 **Korg `A4 = 442Hz` 管乐校音仪**。

---

## 界面预览

### 桌面端 · 浅色主题「宇治朝譜」
![桌面端浅色主题预览](docs/images/pc-light.png)

### 桌面端 · 深色主题「大吉山夜奏」
![桌面端深色主题预览](docs/images/pc-dark.png)

### 移动端自适应 · 随身谱架调音台
<p align="center">
  <img src="docs/images/mobile-dark.png" alt="移动端深色主题预览" width="380" />
</p>

---

## 核心特性

### 1. 京吹双主题与管乐总谱视觉体系
- **「宇治朝譜」（默认浅色）**：灵感源自清晨洒满阳光的北宇治音乐教室棉质乐谱纸（`#FAF6EE`）、冬装水手服深藏青（`#1B2A4A`）、宇治抹茶绿（`#1B5E3C`）与旋转黄铜金（`#C8963E`）。
- **「大吉山夜奏」（深色观测）**：灵感源自夜登大吉山俯瞰宇治川灯火的深靛蓝夜空（`#0B1324`）、舞台追光金（`#E5B85C`）与上低音号玫瑰铜光泽（`#E59368`）。
- **手绘矢量细节与无障碍可读性**：纯内联 SVG 绘制宇治桥拟宝珠栏杆、大吉山展望台天际线与随 CPU 核心负载实时律动的**四活塞补偿式上低音号徽章**；全站数值强制启用等宽对齐数字（`tabular-nums`），满足 WCAG AA/AAA 对比度规范，秒级刷新零抖动。
- **中 · 日 · 英三语无缝切换**：顶部导航栏一键切换简体中文、日语与英语界面文案，偏好自动持久化至本地存储。

### 2. Linux 6.18 主线内核原生硬件采集
- **板载 `SARADC_IN6` Type-C 输入电压实时监测与供电来源识别**：直接读取 RK3588 内置 12 位 `SARADC` 通道 6（原理图 `100kΩ / 8.2kΩ` 分压网络，每秒持久句柄 4 次过采样去极值中位均值滤波以消除开关电源纹波），实时呈现 Type-C 输入电压（`VIN`）、会话最低压降极值及供电健康度；结合 USB Gadget 控制器（`UDC`）握手状态自动区分 **USB 主机 5V 一线通（C2C）**、**5V 独立电源适配器**与 **9V/12V/15V/20V PD 高压快充**，当 5V 轨压降跌破 `4.75V` 时自动触发限频防刷屏的欠压部活日志告警，并基于内核设备树（DTB）硅片动态功耗系数提供零 I2C 总线开销的整板功耗估算参考值。
- **RK3588 8 核大小核声部合奏**：精细区分 `2nd Part` 伴奏声部（`4×Cortex-A55`）与 `1st Part` 主奏声部（`4×Cortex-A76`）。完美兼容 **5V USB-C 单线供电省电四重奏**（`maxcpus=4` 下离线大核优雅渲染为音乐休止符 ***Tacet***，不产生异常 `NaN` 或假死读数）与 **60W PD 满编八重奏**（8 核全开至 `2.4 GHz`），热切换核心在线状态时自动平滑重建采样基线。
- **主线 `Panthor` Mali-G610 GPU 与 `Rocket` 3 核 NPU**：针对 Linux 6.18 主线驱动架构，通过 `power/runtime_active_time` 与 `runtime_suspended_time` 计算真实微秒级活跃占空比，配合 `devfreq` 八阶频率阶梯（`300 ~ 1000 MHz`）与 SCMI 时钟接口实时展示 GPU 及 3 核 NPU（`/dev/accel/accel0`）负载与温度。
- **16GB LPDDR4X 内存和声与 ZRAM 压缩监控**：直观拆解应用真实占用、系统页缓存（Page Cache）与交换空间，实时读取 DDR 频率（`2112 MHz`）及各路 `zram`（如 `lzo-rle`、`zstd`）原始数据量、压缩后体积与实时压缩比。

### 3. 双温域 Korg `442Hz` 校音仪与 `smart-fan` 风压联动
- **双温域综合校音盘**：覆盖 SoC 7 大温区（Package、BigCore0/2、LittleCore、Center、GPU、NPU）、NVMe 3 路 `hwmon` 传感器（Composite 颗粒与主控热点）以及板载 2.5GbE 网卡 PHY 温度。
- **零子进程风扇状态同步与手动微调**：每秒直读 `/run/smart-fan-status.json`（服务未安装时自动回退至内核 `sysfs` `pwmfan` 读数），按 `T_eff = max(T_SoC, T_NVMe + 6°C)` 展示主导温域与音乐力度等级（`Tacet` / `pp` / `p` / `mp` / `mf` / `f` / `ff`）。支持一键预设与带超时自动恢复（TTL `1m / 2m / 5m`）的自定义转速调节，并内置高温防呆保护（当 `T_eff ≥ 68°C` 时强制锁定最低手动转速 `≥ 40%`）。

### 4. NVMe SMART `0E` 零磨损监控与隐私脱敏
- **严格 `≥ 60s` 异步缓存轮询**：后台独立协程每 60 秒调用一次 `nvme smart-log`，日常 1 秒实时温度完全取自内核内存态传感器，杜绝高频唤醒 NVMe 管理队列或产生额外盘体磨损。
- **`0E` 媒体错误基线增量守卫**：自动在数据库中记录首次启动时的 `0E`（`media_errors`）历史基线；历史存量计数值无新增时温和显示为「稳定观察」，一旦检测到新增错误（`Δ > 0`）或 `critical_warning` 异常立即触发醒目红色告警并记入部活日志。
- **硬件标识符隐私保护**：后端采集层自动对 NVMe 硬件序列号进行星号脱敏处理，绝不通过 HTTP 或 SSE 接口明文暴露物理盘唯一序列号。

### 5. 72 小时五线谱趋势与毫秒级多级预聚合
- **五线谱（五線譜）时间序列图表**：以高音谱号（`𝄞`）、低音谱号（`𝄢`）、小节线（`M.01`..`M.06`）与终止双纵线承载三大历史分谱（负载五线谱、温度瀑布谱、网络与磁盘流速谱），支持 `5分钟` / `15分钟` / `1小时` / `6小时` / `24小时` / `72小时` 时间跨度切换及鼠标/触屏滑动游标读数。
- **休止留白（Fermata）断档保留**：设备关机或重启期间不伪造插值连线，自动分段并在空白区间绘制延音休止记号。
- **双连接 SQLite WAL 与三级预聚合**：读写连接分离避免阻塞，每 3 秒写入原始样本并增量更新 `36s / 144s / 432s` 三级 `WITHOUT ROWID` 聚合桶，72 小时全量跨度冷查询耗时 `< 10ms`。

### 6. 防重复计数双层网络、真实私有内存排行与极低开销
- **物理链路与虚拟隧道分离统计**：自动识别物理传输网卡（`usb0`、`enP4p65s0`、`eth*`、`wlan*`）与虚拟 L3 隧道/组网网卡（`tailscale0`、`tun*`、`wg*` 及内核 `ARPHRD_NONE` 接口），独立汇总吞吐速率，彻底解决虚拟网卡封装流量在物理口被重复累加的问题。
- **进程 `RssAnon` 精准内存统计**：通过 `/proc/<pid>/statm` 提取进程真实私有匿名内存（剔除共享文件映射页缓存干扰），准确反映常驻服务真实内存开销。
- **零第三方 pip 依赖 & `< 0.5%` CPU 占用**：后端仅依赖 Python 标准库（`asyncio`、`sqlite3`）与系统包 `python3-psutil`，无需在板端配置虚拟环境或编译第三方二进制包；单核 CPU 平均占用 `< 0.5%`，常驻内存 `< 25 MB`。

---

## 项目目录结构

```text
hibike-rock5b-monitor/
├── README.md                 # 项目说明与部署指南（简体中文）
├── LICENSE                   # MIT 开源许可证
├── backend/                  # 零 pip 依赖 Python asyncio 遥测与静态资源服务
│   ├── __init__.py           # 版本号定义
│   ├── main.py               # 命令行入口、环境变量解析与多周期协程调度器
│   ├── server.py             # 异步 HTTP/1.1 路由、SSE 实时流推送与 SPA 静态托管
│   ├── collectors.py         # Linux 6.18 sysfs/procfs/NVMe/网络/进程/systemd 采集器
│   ├── storage.py            # SQLite WAL 72 小时时序库、三级预聚合查询与事件日志
│   └── fan.py                # smart-fan 双温域状态读取与带 TTL 安全保护的手动调速桥
├── frontend/                 # Vue 3 + TypeScript + Vite 响应式总谱前端
│   ├── index.html            # 首屏零闪烁主题与语言初始化入口
│   ├── vite.config.ts        # Vite 构建与本地开发 API 代理配置
│   └── src/
│       ├── App.vue           # 12 列指挥总谱 Bento 布局与移动端吸顶调音栏编排
│       ├── assets/           # 宇治朝譜 / 大吉山夜奏双主题 CSS 变量与五线谱底纹
│       ├── components/       # 谱面卡片、Korg 442Hz 调音盘、五线谱图表与手绘 SVG 组件
│       ├── composables/      # SSE 自动重连流、历史区间查询、主题与多语言状态管理
│       ├── i18n/             # 中 / 日 / 英三语词典与硬件文案本地化工具
│       ├── types/            # 前后端严格对齐的 TypeScript 数据契约定义
│       └── utils/            # 速率/容量单位格式化与五线谱断档路径分段算法
├── deploy/                   # 板端部署脚本与 systemd 服务单元
│   ├── deploy.sh             # 一键构建前端并同步前后端至目标 ROCK 5B
│   ├── deploy_backend.sh     # 仅同步后端代码与 systemd 服务（保留已部署前端产物）
│   └── hibike-monitor.service# systemd 守护进程单元文件（支持 /etc/default/hibike-monitor）
└── docs/                     # 架构规范、视觉设计文档与界面预览截图
    ├── ARCHITECTURE.md       # 硬件采集路径映射、数据库表结构与 API 详细契约
    ├── DESIGN.md             # 京吹双主题色彩规范、排版层级与响应式交互说明
    └── images/               # 桌面端与移动端实机运行截图
```

---

## 快速开始与部署指南

### 环境要求

- **目标 ROCK 5B 板端**：
  - Radxa ROCK 5B（或同系 RK3588 设备），推荐运行 Armbian / Ubuntu / Debian（主线 Linux `6.12+` / `6.18` 体验最佳，旧版内核亦具备优雅降级兼容）。
  - 系统内置 `Python 3.10+` 及 `python3-psutil`：
    ```bash
    apt update && apt install -y python3-psutil nvme-cli rsync
    ```
  - *(可选)* 若板端已部署 `smart-fan.service`（输出 `/run/smart-fan-status.json` 并监听 `/tmp/pwm-fan-override.json`），面板将自动启用零开销双温域联动与网页手动微调；未安装时自动回退至内核 `hwmon` 原生风扇与传感器读数。
- **本地构建端（或直接在板端构建）**：
  - `Node.js 20+` 与 `npm 10+`（仅前端编译阶段需要，板端运行期无需安装 Node.js）。

---

### 方式一：一键构建并远程部署（推荐）

在已配置好 SSH 免密登录的开发机上，确保 `node` 与 `npm` 已加入标准 `PATH`，执行一键部署脚本：

```bash
# 部署至指定 IP 或主机名（例如局域网 IP、Tailscale 节点 100.x.y.z，或默认 USB-C C2C 地址 root@10.55.0.2）
./deploy/deploy.sh root@<你的_ROCK5B_IP>
```

脚本将自动完成以下步骤：
1. 在本地执行 `vue-tsc` 类型检查与 `vite build`，生成生产静态包 `frontend/dist/`；
2. 将 `frontend/dist/` 与 `backend/` 增量同步至板端 `/opt/hibike-monitor/`；
3. 安装并启用 `/etc/systemd/system/hibike-monitor.service`，自动创建 `/var/lib/hibike-monitor/` 数据目录；
4. 校验 `http://127.0.0.1:12496/healthz` 健康状态，全程不会中断板端任何其他现有服务。

部署完成后，在浏览器访问：
```text
http://<你的_ROCK5B_IP>:12496
```

> 若仅修改了 `backend/` 代码，可单独运行 `./deploy/deploy_backend.sh root@<你的_ROCK5B_IP>` 进行秒级热更新，不会覆盖板端已有的前端静态产物。

---

### 方式二：在 ROCK 5B 本机手动部署

1. **构建前端静态资源**：
   ```bash
   cd frontend
   npm ci
   npm run build
   cd ..
   ```

2. **拷贝运行文件与配置 systemd 自启**：
   ```bash
   sudo mkdir -p /opt/hibike-monitor/backend /opt/hibike-monitor/frontend/dist /var/lib/hibike-monitor
   sudo cp -r backend/*.py /opt/hibike-monitor/backend/
   sudo cp -r frontend/dist/* /opt/hibike-monitor/frontend/dist/
   sudo cp deploy/hibike-monitor.service /etc/systemd/system/hibike-monitor.service

   sudo systemctl daemon-reload
   sudo systemctl enable --now hibike-monitor.service
   ```

3. **验证运行状态**：
   ```bash
   systemctl status hibike-monitor.service
   curl -s http://127.0.0.1:12496/healthz
   ```

---

### 本地前后端联调开发

1. **直接运行后端服务**（支持在任意 Linux 机器上直接启动）：
   ```bash
   python3 -m backend.main --host 0.0.0.0 --port 12496 --db ./tmp_telemetry.db
   ```

2. **启动前端 Vite 热更新开发服**（通过 `HIBIKE_API_TARGET` 将 `/api` 与 `/healthz` 代理至远端 ROCK 5B）：
   ```bash
   cd frontend
   npm install
   HIBIKE_API_TARGET=http://<你的_ROCK5B_IP>:12496 npm run dev
   ```

---

## 环境变量与启动参数配置

后端支持通过命令行参数或环境变量进行灵活配置。使用 `systemd` 部署时，可新建 `/etc/default/hibike-monitor` 写入环境变量并重启服务，无需直接修改 `.service` 文件：

| 环境变量 | 对应命令行参数 | 默认值 | 说明 |
|---|---|---|---|
| `HIBIKE_HOST` | `--host` | `0.0.0.0` | HTTP 与 SSE 服务监听地址 |
| `HIBIKE_PORT` | `--port` | `12496` | HTTP 与 SSE 服务监听端口 |
| `HIBIKE_DB` | `--db` | `/var/lib/hibike-monitor/telemetry.db` | SQLite WAL 72 小时时序数据库文件路径（建议置于根分区避免占满内存盘 `/var/log`） |
| `HIBIKE_STATIC_DIR` | `--static-dir` | `<项目根目录>/frontend/dist` | 前端编译产物静态文件托管目录 |
| `HIBIKE_SERVICES` | `--services` | *(自动探测系统已安装的常用服务)* | 自定义巡检的 `systemd` 服务列表，逗号分隔，支持 `单元名:显示简称`（例如：`smart-fan,ssh,tailscaled,docker:Docker`） |
| `HIBIKE_NVME_DEVICE` | `--nvme-device` | `nvme0n1` | 监控磁盘 I/O 与 SMART 健康度的目标 NVMe 块设备名 |

`/etc/default/hibike-monitor` 配置示例：

```ini
HIBIKE_NVME_DEVICE=nvme0n1
HIBIKE_SERVICES=smart-fan,ssh,NetworkManager,tailscaled,docker
```

---

## API 接口速览

后端在同一端口（默认 `:12496`）同时托管单页前端应用与 REST / SSE 数据接口，所有接口均附带跨域支持头：

| 方法与路径 | 类型 | 功能说明 |
|---|---|---|
| `GET /healthz` | `application/json` | 服务健康检查，返回版本号、运行时长、数据库连接状态、当前 SSE 客户端数与最新采样时间戳 |
| `GET /api/live` | `application/json` | 获取最新一帧完整硬件快照（系统信息、电源编成、8 核 CPU、GPU、NPU、内存/ZRAM、全温区、风扇、NVMe I/O 与 SMART、双层网络、高占用进程、常驻服务、指挥标语） |
| `GET /api/stream` | `text/event-stream` | 1 秒级 SSE 实时推送流（事件名 `snapshot`），内置空闲心跳与断线自动清理机制 |
| `GET /api/history?range=15m` | `application/json` | 查询历史时序曲线数据，支持 `5m`、`15m`、`1h`、`6h`、`24h`（`1d`）、`72h`（`3d`）六档窗口 |
| `GET /api/events?hours=72&limit=100` | `application/json` | 查询部活日志（系统启动、电源核心编成切换、手动调速、高低温越界、NVMe `0E` 异常、常驻服务状态变更） |
| `GET /api/fan` | `application/json` | 获取当前双温域智能风扇实时状态与温控曲线配置 |
| `POST /api/fan` | `application/json` | 设定手动转速覆盖 `{"mode":"manual","duty_pct":55,"ttl_sec":120}` 或恢复自动温控 `{"mode":"auto"}` |

---

## 深入技术文档

- **[系统架构与硬件遥测规范 (`docs/ARCHITECTURE.md`)](docs/ARCHITECTURE.md)**：详述 Linux 6.18 主线内核 `sysfs`/`procfs` 传感器路径、离线核心安全采集规则、SQLite WAL 三级预聚合模型与完整 JSON 字段契约。
- **[京吹视觉与交互设计规范 (`docs/DESIGN.md`)](docs/DESIGN.md)**：详述「宇治朝譜」与「大吉山夜奏」双主题色彩令牌、谱面排版体系、Korg `442Hz` 调音仪与五线谱响应式设计细节。

---

## 致谢与开源协议

- 界面美学与音乐符号灵感致敬武田绫乃原著、京都动画制作的《吹响吧！上低音号》（*響け！ユーフォニアム*）；本项目为非商业开源硬件工具，不包含任何受版权保护的官方原画或音频素材。
- 本项目基于 **[MIT License](LICENSE)** 开源发布（Copyright © 2026 SeeFlowerX）。
