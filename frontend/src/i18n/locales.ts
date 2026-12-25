import type {
  HibikeLocale,
  MottoInfo,
  NetworkInterface,
  PowerProfile,
  RehearsalEvent,
  ServiceEntry,
} from '@/types/telemetry'
import type { ToneGrade } from '@/utils/formatters'

export interface HibikeMessages {
  masthead: {
    mobileBrand: string
    headlinePrefix: string
    uptimePrefix: string
    liveFull: string
    liveShort: string
    pollingFull: string
    pausedFull: string
    reconnectingFull: string
    errorFull: string
    connectingFull: string
    cadence1s: string
    cadencePaused: string
    themeLight: string
    themeDark: string
    themeToggleAria: string
    euphoniumTitle: string
    movements: {
      all: string
      tuner: string
      ensemble: string
      history: string
      roster: string
    }
  }
  tuner: {
    title: string
    domainWait: string
    domainNvme: string
    domainSoc: string
    pitchOk: string
    pitchHot: string
    effLabel: string
    breathLabel: string
    modeAuto: string
    modeManual: (sec: number) => string
    presetAuto: string
    presetFine: string
    manualDutyLabel: string
    ttl1m: string
    ttl2m: string
    ttl5m: string
    applyBtn: string
    phyWord: string
    expandSensors: (count: number, open: boolean) => string
  }
  cpu: {
    title: string
    quartetBadge: string
    octetBadge: string
    totalCpu: string
    loadAvg: string
    threads: string
    coresActive: (on: number, total: number) => string
    part2Title: string
    part1Title: string
    tacetStripLabel: string
    tacetStripNote: (maxMhz: number) => string
    powerStrip: {
      vinLabel: string
      healthOk: string
      healthDroop: string
      sourceUsbHost5v: string
      sourceAdapter5v: string
      sourceAdapterHv: (railV: number) => string
      minVolt: (minV: string) => string
      estPower: (watts: string) => string
    }
  }
  gpuNpu: {
    title: string
    gpuLoad: string
    gpuTemp: string
    stateActive: string
    stateIdle: string
    oppTitle: string
    npuLabel: string
  }
  memory: {
    title: string
    appUsed: string
    pageCache: string
    availPrefix: string
    legendApp: string
    legendCache: string
    legendSwap: string
  }
  nvme: {
    title: string
    smartLoading: string
    smartAlert: (err: number, delta: number) => string
    smartWatch: (err: number) => string
    smartClean: string
    liveRead: string
    liveWrite: string
    bootRwKey: string
    bootRwVal: (r: string, w: string) => string
    lifetimeKey: string
    healthKey: string
    healthVal: (spare: number, wear: number, hours: string) => string
    rootfsLabel: (mount: string, avail: string) => string
  }
  history: {
    title: string
    ranges: {
      r5m: string
      r15m: string
      r1h: string
      r6h: string
      r24h: string
      r72h: string
    }
    loadingBtn: string
    pointsBtn: (n: number) => string
    expandBtn: string
    collapseBtn: string
    waitingSamples: string
    latestPrefix: string
    restWord: string
    emptyStaffMsg: string
    gapCount: (n: number) => string
    staff1Title: string
    staff2Title: string
    staff3Title: string
    series: {
      cpu: string
      gpu: string
      mem: string
      npu: string
      eff: string
      nvme: string
      soc: string
      gpuT: string
      npuT: string
      netRx: string
      netTx: string
      diskW: string
      diskR: string
    }
  }
  network: {
    title: string
    daemonHealthy: (ok: number, total: number) => string
    physTransport: string
    tunOverlay: string
    noIpv4: string
  }
  processes: {
    title: string
    tabCpu: string
    tabMem: string
    loading: string
  }
  logbook: {
    title: string
    tabAll: (n: number) => string
    tabWarn: (n: number) => string
    emptyTitle: string
    emptyWarnOnly: string
    emptyAll: string
  }
  colophon: {
    left: string
    right: string
  }
}

export const HIBIKE_MESSAGES: Record<HibikeLocale, HibikeMessages> = {
  /* =========================================================================
     1. 简体中文 · 京吹融合 (Default — Crisp Single-Line Labels + 京吹 Emblems)
     ========================================================================= */
  zh: {
    masthead: {
      mobileBrand: '北宇治',
      headlinePrefix: '北宇治高校吹奏楽部 · ',
      uptimePrefix: '运行',
      liveFull: '实时 442Hz',
      liveShort: '实时',
      pollingFull: '轮询中',
      pausedFull: '已休止',
      reconnectingFull: '重连中',
      errorFull: '待连接',
      connectingFull: '连接中',
      cadence1s: '♩ 1s',
      cadencePaused: '休止',
      themeLight: '宇治朝譜',
      themeDark: '大吉山夜奏',
      themeToggleAria: '切换浅色宇治朝谱与深色大吉山夜奏主题',
      euphoniumTitle: '北宇治四活塞上低音号 (点击奏响 442Hz 共鸣)',
      movements: {
        all: '全部总谱',
        tuner: '调音·风压',
        ensemble: '核心·存储',
        history: '五线谱趋势',
        roster: '网络·日志',
      },
    },
    tuner: {
      title: '双温域校音 & 风压',
      domainWait: '温控待机',
      domainNvme: 'NVMe 主导',
      domainSoc: 'SoC 主导',
      pitchOk: '▼ 442Hz 甜点区',
      pitchHot: '♯ 高温警戒',
      effLabel: '等效温度 T_eff',
      breathLabel: '智能风扇',
      modeAuto: '自动曲线',
      modeManual: (s) => `手动 ${s}s`,
      presetAuto: '自动',
      presetFine: '自定义',
      manualDutyLabel: '手动转速',
      ttl1m: '1分钟',
      ttl2m: '2分钟',
      ttl5m: '5分钟',
      applyBtn: '应用',
      phyWord: '网卡',
      expandSensors: (n, open) => (open ? `收起 ▴` : `${n} 温区 ▾`),
    },
    cpu: {
      title: '8核 CPU 合奏',
      quartetBadge: '5V 四重奏',
      octetBadge: '60W 八重奏',
      totalCpu: '总负载',
      loadAvg: '系统负载 (1/5/15m)',
      threads: '活跃线程',
      coresActive: (on, total) => `${on}/${total} 核在线`,
      part2Title: '2nd Part · 伴奏小核 4×A55',
      part1Title: '1st Part · 主奏大核 4×A76',
      tacetStripLabel: '1st Part · 主奏大核 4×A76',
      tacetStripNote: (maxMhz) => `5V 省电休止 · ≤${maxMhz}MHz`,
      powerStrip: {
        vinLabel: 'Type-C 输入',
        healthOk: '压降正常',
        healthDroop: '压降告警',
        sourceUsbHost5v: 'C2C 5V 主机',
        sourceAdapter5v: '5V 独立电源',
        sourceAdapterHv: (railV) => `${railV}V PD 快充`,
        minVolt: (minV) => `最低 ${minV}`,
        estPower: (watts) => `≈${watts} 估算`,
      },
    },
    gpuNpu: {
      title: 'GPU & 3核 NPU',
      gpuLoad: 'GPU 负载',
      gpuTemp: 'GPU 温度',
      stateActive: '活跃',
      stateIdle: '休眠',
      oppTitle: 'GPU 频率阶梯',
      npuLabel: 'Rocket NPU (3核)',
    },
    memory: {
      title: '16GB 内存 & ZRAM',
      appUsed: '应用占用',
      pageCache: '系统缓存',
      availPrefix: '可用',
      legendApp: '应用',
      legendCache: '缓存',
      legendSwap: '交换',
    },
    nvme: {
      title: 'NVMe 存储 & 0E',
      smartLoading: '0E 读取中',
      smartAlert: (err, d) => `0E: ${err} (Δ+${d})`,
      smartWatch: (err) => `0E: ${err} 稳定`,
      smartClean: '0E: 0 健康',
      liveRead: '实时读取',
      liveWrite: '实时写入',
      bootRwKey: '开机累计',
      bootRwVal: (r, w) => `读 ${r} · 写 ${w}`,
      lifetimeKey: '终身读写',
      healthKey: '健康寿命',
      healthVal: (spare, wear, hours) => `备用 ${spare}% · 损耗 ${wear}% · ${hours}h`,
      rootfsLabel: (mount, avail) => `系统盘 ${mount} (余 ${avail})`,
    },
    history: {
      title: '五线谱历史 (72h)',
      ranges: {
        r5m: '5分钟',
        r15m: '15分钟',
        r1h: '1小时',
        r6h: '6小时',
        r24h: '24小时',
        r72h: '72小时',
      },
      loadingBtn: '加载…',
      pointsBtn: (n) => `↻ ${n}`,
      expandBtn: '⤢ 全宽',
      collapseBtn: '⤡ 三列',
      waitingSamples: '采样中…',
      latestPrefix: '当前',
      restWord: '休止',
      emptyStaffMsg: '♪ 正在记录五线谱采样 (每3秒写入)…',
      gapCount: (n) => `留白 ${n}`,
      staff1Title: 'I. 负载五线谱',
      staff2Title: 'II. 温度瀑布谱',
      staff3Title: 'III. 网络与磁盘',
      series: {
        cpu: 'CPU',
        gpu: 'GPU',
        mem: '内存',
        npu: 'NPU',
        eff: 'T_eff',
        nvme: 'NVMe',
        soc: 'SoC',
        gpuT: 'GPU',
        npuT: 'NPU',
        netRx: 'RX',
        netTx: 'TX',
        diskW: '写',
        diskR: '读',
      },
    },
    network: {
      title: '网络 & 常驻服务',
      daemonHealthy: (ok, total) => `${ok}/${total} 正常`,
      physTransport: '物理传输链路',
      tunOverlay: 'TUN 虚拟链路',
      noIpv4: '未连接',
    },
    processes: {
      title: '高占用进程',
      tabCpu: 'CPU',
      tabMem: '内存',
      loading: '采样中…',
    },
    logbook: {
      title: '部活日志',
      tabAll: (n) => `全部 ${n}`,
      tabWarn: (n) => `告警 ${n}`,
      emptyTitle: '♪ 全声部音准稳定',
      emptyWarnOnly: '近 72 小时无高温、NVMe 0E 增长或服务异常。',
      emptyAll: '暂无事件记录。',
    },
    colophon: {
      left: '北宇治高校吹奏楽部 · ROCK 5B 硬件演奏观测台',
      right: 'Linux 6.18 · A4 = 442 Hz · 次の曲が始まるのです！',
    },
  },

  /* =========================================================================
     2. 日本語 · 北宇治総譜 (100% Pure Idiomatic Japanese, Concise & Crisp)
     ========================================================================= */
  ja: {
    masthead: {
      mobileBrand: '北宇治',
      headlinePrefix: '北宇治高校吹奏楽部 · ',
      uptimePrefix: '稼働',
      liveFull: 'LIVE 442Hz',
      liveShort: 'LIVE',
      pollingFull: '同期中',
      pausedFull: '休止中',
      reconnectingFull: '再接続',
      errorFull: '待機中',
      connectingFull: '接続中',
      cadence1s: '♩ 1s',
      cadencePaused: '休止',
      themeLight: '宇治朝譜',
      themeDark: '大吉山夜奏',
      themeToggleAria: '宇治朝譜と大吉山夜奏テーマを切替',
      euphoniumTitle: '北宇治ユーフォニアム (クリックで442Hz和音共鳴)',
      movements: {
        all: '総譜すべて',
        tuner: '調音・風圧',
        ensemble: '声部・記憶',
        history: '五線譜履歴',
        roster: '通信・日誌',
      },
    },
    tuner: {
      title: '二系統調音 & 風圧',
      domainWait: '待機中',
      domainNvme: 'NVMe 主導',
      domainSoc: 'SoC 主導',
      pitchOk: '▼ 442Hz 安定域',
      pitchHot: '♯ 高温警戒',
      effLabel: '実効温度 T_eff',
      breathLabel: 'ブレス風圧',
      modeAuto: '自動温調',
      modeManual: (s) => `手動 ${s}s`,
      presetAuto: '自動',
      presetFine: '微調整',
      manualDutyLabel: '手動風量',
      ttl1m: '1分',
      ttl2m: '2分',
      ttl5m: '5分',
      applyBtn: '適用',
      phyWord: 'PHY',
      expandSensors: (n, open) => (open ? `閉じる ▴` : `${n} 温度帯 ▾`),
    },
    cpu: {
      title: '8コア CPU 合奏',
      quartetBadge: '5V 四重奏',
      octetBadge: '60W 八重奏',
      totalCpu: '合奏総負荷',
      loadAvg: 'LoadAvg (1/5/15m)',
      threads: '稼働スレッド',
      coresActive: (on, total) => `${on}/${total} 稼働`,
      part2Title: '2nd Part · 伴奏パート 4×A55',
      part1Title: '1st Part · 主奏パート 4×A76',
      tacetStripLabel: '1st Part · 主奏パート 4×A76',
      tacetStripNote: (maxMhz) => `5V 省電力休止 · ≤${maxMhz}MHz`,
      powerStrip: {
        vinLabel: 'Type-C 入力',
        healthOk: '電圧安定',
        healthDroop: '電圧低下',
        sourceUsbHost5v: 'C2C 5V 給電',
        sourceAdapter5v: '5V 外部電源',
        sourceAdapterHv: (railV) => `${railV}V PD 給電`,
        minVolt: (minV) => `最低 ${minV}`,
        estPower: (watts) => `≈${watts} 推定`,
      },
    },
    gpuNpu: {
      title: 'GPU & NPU',
      gpuLoad: 'GPU 負荷',
      gpuTemp: 'GPU 温度',
      stateActive: '稼働',
      stateIdle: '待機',
      oppTitle: 'GPU 周波数ラダー',
      npuLabel: 'Rocket NPU (3コア)',
    },
    memory: {
      title: '16GB メモリ',
      appUsed: 'アプリ使用',
      pageCache: 'キャッシュ',
      availPrefix: '空き',
      legendApp: '使用',
      legendCache: 'キャッシュ',
      legendSwap: 'Swap',
    },
    nvme: {
      title: 'NVMe 書庫 & 0E',
      smartLoading: '0E 読込中',
      smartAlert: (err, d) => `0E: ${err} (Δ+${d})`,
      smartWatch: (err) => `0E: ${err} 安定`,
      smartClean: '0E: 0 正常',
      liveRead: '読込速度',
      liveWrite: '書込速度',
      bootRwKey: '起動後累計',
      bootRwVal: (r, w) => `読 ${r} · 書 ${w}`,
      lifetimeKey: '生涯書込量',
      healthKey: 'SMART 寿命',
      healthVal: (spare, wear, hours) => `予備 ${spare}% · 消耗 ${wear}% · ${hours}h`,
      rootfsLabel: (mount, avail) => `Rootfs ${mount} (空き ${avail})`,
    },
    history: {
      title: '五線譜履歴 (72h)',
      ranges: {
        r5m: '5分',
        r15m: '15分',
        r1h: '1時間',
        r6h: '6時間',
        r24h: '24時間',
        r72h: '72時間',
      },
      loadingBtn: '読込…',
      pointsBtn: (n) => `↻ ${n}`,
      expandBtn: '⤢ 全幅',
      collapseBtn: '⤡ 3列',
      waitingSamples: '待機中…',
      latestPrefix: '最新',
      restWord: '休止',
      emptyStaffMsg: '♪ 五線譜サンプル収録中 (3秒間隔)…',
      gapCount: (n) => `留白 ${n}`,
      staff1Title: 'I. 負荷五線譜',
      staff2Title: 'II. 温度推移譜',
      staff3Title: 'III. 通信・I/O',
      series: {
        cpu: 'CPU',
        gpu: 'GPU',
        mem: 'RAM',
        npu: 'NPU',
        eff: 'T_eff',
        nvme: 'NVMe',
        soc: 'SoC',
        gpuT: 'GPU',
        npuT: 'NPU',
        netRx: 'RX',
        netTx: 'TX',
        diskW: '書込',
        diskR: '読込',
      },
    },
    network: {
      title: '通信 & 常駐編成',
      daemonHealthy: (ok, total) => `${ok}/${total} 正常`,
      physTransport: '物理伝送回線',
      tunOverlay: 'TUN 仮想回線',
      noIpv4: '未接続',
    },
    processes: {
      title: '首席プロセス',
      tabCpu: 'CPU',
      tabMem: 'RAM',
      loading: '集計中…',
    },
    logbook: {
      title: '部活日誌',
      tabAll: (n) => `全件 ${n}`,
      tabWarn: (n) => `警戒 ${n}`,
      emptyTitle: '♪ 全パート音程安定',
      emptyWarnOnly: '直近72時間に温度警告・0E増加・異常はありません。',
      emptyAll: '記録待機中です。',
    },
    colophon: {
      left: '北宇治高校吹奏楽部 · ROCK 5B 演奏会総譜モニター',
      right: 'Linux 6.18 · A4 = 442 Hz · 次の曲が始まるのです！',
    },
  },

  /* =========================================================================
     3. English · Concert Score (Crisp Non-Truncating Single-Line Labels)
     ========================================================================= */
  en: {
    masthead: {
      mobileBrand: 'Kitauji',
      headlinePrefix: 'Kitauji Band · ',
      uptimePrefix: 'Up',
      liveFull: 'LIVE 442Hz',
      liveShort: 'LIVE',
      pollingFull: 'POLLING',
      pausedFull: 'PAUSED',
      reconnectingFull: 'RETRYING',
      errorFull: 'WAITING',
      connectingFull: 'TUNING',
      cadence1s: '♩ 1s',
      cadencePaused: 'Pause',
      themeLight: 'Uji Light',
      themeDark: 'Uji Dark',
      themeToggleAria: 'Toggle Light and Dark themes',
      euphoniumTitle: 'Kitauji 4-Valve Euphonium (Click for 442Hz chord)',
      movements: {
        all: 'Full Score',
        tuner: 'Tuner & Fan',
        ensemble: 'CPU & RAM',
        history: 'Staff Charts',
        roster: 'Net & Logs',
      },
    },
    tuner: {
      title: 'Thermal & Fan',
      domainWait: 'Standby',
      domainNvme: 'NVMe Driven',
      domainSoc: 'SoC Driven',
      pitchOk: '▼ 442Hz In Tune',
      pitchHot: '♯ High Temp',
      effLabel: 'Effective T_eff',
      breathLabel: 'Smart Fan',
      modeAuto: 'Auto Curve',
      modeManual: (s) => `Manual ${s}s`,
      presetAuto: 'Auto',
      presetFine: 'Custom',
      manualDutyLabel: 'Duty',
      ttl1m: '1m',
      ttl2m: '2m',
      ttl5m: '5m',
      applyBtn: 'Apply',
      phyWord: 'PHY',
      expandSensors: (n, open) => (open ? `Hide ▴` : `${n} Zones ▾`),
    },
    cpu: {
      title: '8-Core CPU',
      quartetBadge: '5V Quartet',
      octetBadge: '60W Octet',
      totalCpu: 'Total CPU',
      loadAvg: 'LoadAvg (1/5/15m)',
      threads: 'Threads',
      coresActive: (on, total) => `${on}/${total} Online`,
      part2Title: '2nd Part · Accompaniment 4×A55',
      part1Title: '1st Part · Soloists 4×A76',
      tacetStripLabel: '1st Part · Soloists 4×A76',
      tacetStripNote: (maxMhz) => `5V C2C Rest · ≤${maxMhz}MHz`,
      powerStrip: {
        vinLabel: 'Type-C VIN',
        healthOk: 'Rail OK',
        healthDroop: 'Droop',
        sourceUsbHost5v: 'C2C 5V Host',
        sourceAdapter5v: '5V Adapter',
        sourceAdapterHv: (railV) => `${railV}V PD In`,
        minVolt: (minV) => `Min ${minV}`,
        estPower: (watts) => `Est. ${watts}`,
      },
    },
    gpuNpu: {
      title: 'GPU & NPU',
      gpuLoad: 'GPU Load',
      gpuTemp: 'GPU Temp',
      stateActive: 'Active',
      stateIdle: 'Idle',
      oppTitle: 'GPU Frequency Ladder',
      npuLabel: 'Rocket NPU (3-Core)',
    },
    memory: {
      title: '16GB RAM & ZRAM',
      appUsed: 'App Used',
      pageCache: 'Cache',
      availPrefix: 'Free',
      legendApp: 'App',
      legendCache: 'Cache',
      legendSwap: 'Swap',
    },
    nvme: {
      title: 'NVMe & SMART',
      smartLoading: '0E Loading',
      smartAlert: (err, d) => `0E: ${err} (Δ+${d})`,
      smartWatch: (err) => `0E: ${err} Stable`,
      smartClean: '0E: 0 Clean',
      liveRead: 'Read Rate',
      liveWrite: 'Write Rate',
      bootRwKey: 'Since Boot',
      bootRwVal: (r, w) => `R ${r} · W ${w}`,
      lifetimeKey: 'Lifetime',
      healthKey: 'SMART Health',
      healthVal: (spare, wear, hours) => `Spare ${spare}% · Wear ${wear}% · ${hours}h`,
      rootfsLabel: (mount, avail) => `Rootfs ${mount} (${avail} free)`,
    },
    history: {
      title: 'Staff History',
      ranges: {
        r5m: '5m',
        r15m: '15m',
        r1h: '1h',
        r6h: '6h',
        r24h: '24h',
        r72h: '72h',
      },
      loadingBtn: 'Load…',
      pointsBtn: (n) => `↻ ${n}`,
      expandBtn: '⤢ Wide',
      collapseBtn: '⤡ 3-Col',
      waitingSamples: 'Sampling…',
      latestPrefix: 'Now',
      restWord: 'Rest',
      emptyStaffMsg: '♪ Recording 5-line staff samples (every 3s)…',
      gapCount: (n) => `${n} Gap${n > 1 ? 's' : ''}`,
      staff1Title: 'I. Load Staff',
      staff2Title: 'II. Temp Staff',
      staff3Title: 'III. Net & I/O',
      series: {
        cpu: 'CPU',
        gpu: 'GPU',
        mem: 'RAM',
        npu: 'NPU',
        eff: 'T_eff',
        nvme: 'NVMe',
        soc: 'SoC',
        gpuT: 'GPU',
        npuT: 'NPU',
        netRx: 'RX',
        netTx: 'TX',
        diskW: 'Write',
        diskR: 'Read',
      },
    },
    network: {
      title: 'Net & Services',
      daemonHealthy: (ok, total) => `${ok}/${total} Active`,
      physTransport: 'Physical Link',
      tunOverlay: 'TUN Overlay',
      noIpv4: 'Down',
    },
    processes: {
      title: 'Top Processes',
      tabCpu: 'CPU',
      tabMem: 'RAM',
      loading: 'Sampling…',
    },
    logbook: {
      title: 'Logbook',
      tabAll: (n) => `All ${n}`,
      tabWarn: (n) => `Alert ${n}`,
      emptyTitle: '♪ All Sections In Tune',
      emptyWarnOnly: 'No thermal warnings, 0E increments, or service failures in 72h.',
      emptyAll: 'Awaiting logbook events…',
    },
    colophon: {
      left: 'Kitauji Concert Band · ROCK 5B Hardware Observatory',
      right: 'Linux 6.18 · A4 = 442 Hz · And the Next Piece Begins!',
    },
  },
}

/* =========================================================================
   Single-Line Backend Payload Localizers
   ========================================================================= */

export function localizePowerBadge(power: PowerProfile | null | undefined, locale: HibikeLocale): string {
  const cap = power?.max_freq_cap_mhz ?? 1200
  const prof = power?.profile ?? 'c2c_quartet'
  const vin = power?.vin_v != null && Number.isFinite(power.vin_v) ? `${power.vin_v.toFixed(2)}V` : null
  const rail = power?.rail_nominal_v ?? (prof === 'full_octet' ? 20 : 5)
  const src = power?.source_kind ?? 'unknown'

  if (vin) {
    if (src === 'adapter_hv' || prof === 'full_octet') {
      if (locale === 'zh') return `${rail}V PD 八重奏 · ${vin}`
      if (locale === 'ja') return `${rail}V PD 八重奏 · ${vin}`
      return `${rail}V PD Octet · ${vin}`
    }
    if (src === 'adapter_5v') {
      if (locale === 'zh') return `5V 独立供电 · ${vin}`
      if (locale === 'ja') return `5V 外部給電 · ${vin}`
      return `5V Adapter · ${vin}`
    }
    if (locale === 'zh') return `5V C2C 四重奏 · ${vin}`
    if (locale === 'ja') return `5V C2C 四重奏 · ${vin}`
    return `5V C2C Quartet · ${vin}`
  }

  if (prof === 'full_octet') {
    if (locale === 'zh') return '60W 满编八重奏'
    if (locale === 'ja') return '60W 満編八重奏'
    return '60W Full Octet'
  }
  if (locale === 'zh') return `5V 四重奏 ≤${cap}MHz`
  if (locale === 'ja') return `5V 四重奏 ≤${cap}MHz`
  return `5V Quartet ≤${cap}MHz`
}

export function localizeSingleMotto(
  motto: MottoInfo | null | undefined,
  locale: HibikeLocale,
): { level: string; text: string } {
  const rawLevel = motto?.level ?? 'harmony'
  const level = rawLevel === 'caution' ? 'warm' : rawLevel

  if (locale === 'zh') {
    if (motto?.zh && (level === 'alert' || level === 'warm' || motto.zh.startsWith('「'))) {
      const zh = motto.zh.startsWith('「') ? motto.zh : `「${motto.zh}」`
      return { level, text: zh }
    }
    if (level === 'alert') return { level, text: '「音准警戒！」请检查供电、散热风道与服务状态' }
    if (level === 'warm') return { level, text: '「强奏段落！」风扇已自动提速排热中' }
    return { level, text: '「北宇治ファイト！」全声部音准稳定 · 442Hz 静音合奏中' }
  }
  if (locale === 'ja') {
    if (motto?.jp && (level === 'alert' || level === 'warm' || motto.jp.startsWith('「'))) {
      const jp = motto.jp.startsWith('「') ? motto.jp : `「${motto.jp}」`
      return { level, text: jp }
    }
    if (level === 'alert') return { level, text: '「ピッチ警戒！」給電・冷却または常駐編成を確認' }
    if (level === 'warm') return { level, text: '「フォルテ演奏中！」ブレス風量を自動増強中' }
    return { level, text: '「北宇治ファイト！」全パート音程安定 · 442Hz 合奏良好' }
  }
  if (motto?.en) {
    const en = motto.en.startsWith('“') ? motto.en : `“${motto.en}”`
    return { level, text: en }
  }
  if (level === 'alert') return { level, text: '“Fortissimo Alert!” Check power & thermal airflow' }
  if (level === 'warm') return { level, text: '“Forte Passage!” Smart-fan airflow boosted' }
  return { level, text: '“Kitauji, Fight!” All sections in tune · 442Hz cruise' }
}

export function localizeDynamicCompact(
  markRaw: string | null | undefined,
  dutyPct: number,
  locale: HibikeLocale,
): { mark: string; label: string; tone: ToneGrade } {
  const m = (markRaw || '').toLowerCase()
  const table: Record<
    string,
    { mark: string; tone: ToneGrade; label: Record<HibikeLocale, string> }
  > = {
    tacet: {
      mark: 'Tacet',
      tone: 'cool',
      label: { zh: '休止静音', ja: '休止静音', en: 'Silent' },
    },
    pp: {
      mark: 'pp',
      tone: 'matcha',
      label: { zh: '极弱微风', ja: '極弱微風', en: 'Very Soft' },
    },
    p: {
      mark: 'p',
      tone: 'matcha',
      label: { zh: '轻柔弱奏', ja: '軽柔弱音', en: 'Soft' },
    },
    mp: {
      mark: 'mp',
      tone: 'matcha',
      label: { zh: '稳定巡航', ja: '安定巡航', en: 'Steady' },
    },
    mf: {
      mark: 'mf',
      tone: 'warm',
      label: { zh: '中强支撑', ja: '中強送風', en: 'Moderate' },
    },
    f: {
      mark: 'f',
      tone: 'warm',
      label: { zh: '强奏散热', ja: '強奏冷却', en: 'Strong' },
    },
    ff: {
      mark: 'ff',
      tone: 'crimson',
      label: { zh: '满速排热', ja: '全力排熱', en: 'Full Blast' },
    },
  }

  let key = 'ff'
  if (m === 'tacet' || dutyPct <= 0.5) key = 'tacet'
  else if (m === 'pp' || dutyPct <= 25) key = 'pp'
  else if (m === 'p' || dutyPct <= 40) key = 'p'
  else if (m === 'mp' || dutyPct <= 55) key = 'mp'
  else if (m === 'mf' || dutyPct <= 70) key = 'mf'
  else if (m === 'f' || dutyPct <= 85) key = 'f'

  const entry = table[key]!
  return {
    mark: entry.mark,
    tone: entry.tone,
    label: entry.label[locale],
  }
}

export function localizeNvmeSensorName(rawLabel: string, locale: HibikeLocale): string {
  const low = rawLabel.toLowerCase()
  if (low.includes('comp')) {
    return locale === 'zh' ? 'NVMe 颗粒' : locale === 'ja' ? 'NVMe 複合' : 'NVMe Comp'
  }
  if (low.includes('1')) {
    return locale === 'zh' ? 'NVMe 主控1' : locale === 'ja' ? 'NVMe 主1' : 'NVMe S1'
  }
  if (low.includes('2')) {
    return locale === 'zh' ? 'NVMe 主控2' : locale === 'ja' ? 'NVMe 主2' : 'NVMe S2'
  }
  return `NVMe ${rawLabel}`
}

export function localizeInterfaceShortTag(iface: NetworkInterface, locale: HibikeLocale): string {
  const name = iface.name
  if (name === 'usb0') return 'C2C'
  if (name.startsWith('enP') || name.startsWith('eth')) return '2.5G'
  if (name.startsWith('wl') || name.startsWith('wlan')) return 'Wi-Fi'
  if (name.startsWith('tailscale')) return locale === 'zh' ? '组网' : 'Mesh'
  return iface.kind === 'tunnel' ? 'TUN' : 'LAN'
}

export function localizeServiceDisplayName(svc: ServiceEntry): string {
  if (svc.short_name === 'qbittorrent') return 'qBittorrent'
  return svc.short_name
}

export function localizeRehearsalEvent(
  ev: RehearsalEvent,
  locale: HibikeLocale,
): { title: string; detail: string } {
  const rawTitle = ev.title
  const rawDetail = ev.detail

  // Condense verbose 3-line SQLite startup banner into a crisp 1-line summary in every locale!
  if (rawTitle.includes('演奏会モニター起動') || rawDetail.includes('current-rockchip64')) {
    const kernMatch = rawDetail.match(/Linux\s+([0-9.]+)/)
    const kern = kernMatch ? `Linux ${kernMatch[1]}` : 'Linux 6.18.65'
    const coresMatch = rawDetail.match(/\((\d+\/\d+)\s*cores\)/)
    const cores = coresMatch ? coresMatch[1] : '4/8'
    const errMatch = rawDetail.match(/0E=\d+/)
    const errTag = errMatch ? errMatch[0] : '0E=1'
    const vinMatch = rawDetail.match(/VIN\s+([0-9.]+V)/)
    const vinTag = vinMatch ? ` · VIN ${vinMatch[1]}` : ''
    const isC2c = rawDetail.includes('C2C')

    if (locale === 'zh') {
      return {
        title: '监控已启动',
        detail: `${kern} · ${isC2c ? '5V C2C 四重奏' : '满编八重奏'} (${cores}核)${vinTag} · NVMe ${errTag}`,
      }
    }
    if (locale === 'ja') {
      return {
        title: 'モニター起動',
        detail: `${kern} · ${isC2c ? '5V C2C 四重奏' : '満編八重奏'} (${cores}コア)${vinTag} · NVMe ${errTag}`,
      }
    }
    return {
      title: 'Monitor Started',
      detail: `${kern} · ${isC2c ? '5V C2C Quartet' : 'Full Octet'} (${cores} cores)${vinTag} · NVMe ${errTag}`,
    }
  }

  if (rawTitle.includes('Type-C 入力電圧低下注意')) {
    if (locale === 'zh') {
      return {
        title: 'Type-C 压降告警',
        detail: rawDetail.replace('警戒閾値', '告警阈值'),
      }
    }
    if (locale === 'ja') {
      return { title: 'Type-C 電圧低下', detail: rawDetail }
    }
    return {
      title: 'VIN Droop Alert',
      detail: rawDetail.replace('最低', 'min').replace('警戒閾値', 'threshold'),
    }
  }

  if (rawTitle.includes('演奏編成モード切替')) {
    if (locale === 'zh') {
      return {
        title: '电源编成切换',
        detail: rawDetail
          .replace('室内四重奏', '省电四重奏')
          .replace('限頻八重奏', '限频八重奏')
          .replace('満編八重奏', '满编八重奏')
          .replace('cores online', '核在线'),
      }
    }
    if (locale === 'ja') {
      return { title: '電源編成切替', detail: rawDetail }
    }
    return {
      title: 'Power Mode Switch',
      detail: rawDetail
        .replace(' · 室内四重奏', ' Quartet')
        .replace(' · 限頻八重奏', ' Capped Octet')
        .replace(' · 満編八重奏', ' Full Octet'),
    }
  }

  if (locale === 'ja') {
    let jaTitle = rawTitle.replace(/温控/g, '温調').replace(/省電(?![力])/g, '省電力')
    if (jaTitle.includes('手動ブレス指揮設定')) jaTitle = '手動風量設定'
    else if (jaTitle.includes('自動温調曲線に復帰')) jaTitle = '自動温調復帰'
    else if (jaTitle.startsWith('常駐声部停止:')) jaTitle = jaTitle.replace('常駐声部停止:', '停止:')
    else if (jaTitle.startsWith('常駐声部復帰:')) jaTitle = jaTitle.replace('常駐声部復帰:', '復帰:')
    return {
      title: jaTitle,
      detail: rawDetail.replace(/温控/g, '温調').replace(/省電(?![力])/g, '省電力'),
    }
  }

  let title = rawTitle
  let detail = rawDetail

  if (locale === 'zh') {
    if (title.includes('手動ブレス指揮設定')) title = '已设手动风速'
    else if (title.includes('自動温控曲線に復帰')) title = '恢复自动温控'
    else if (title.startsWith('常駐声部停止:')) title = title.replace('常駐声部停止:', '停止:')
    else if (title.startsWith('常駐声部復帰:')) title = title.replace('常駐声部復帰:', '恢复:')
    else if (title.includes('温度上昇注意')) title = title.replace('温度上昇注意', '高温注意')
    else if (title.includes('高温')) title = title.replace('警戒', '告警')
    else if (title.includes('異常検知')) title = title.replace('異常検知', '异常告警')

    detail = detail
      .replace('満編八重奏', '满编八重奏')
      .replace('手動風量', '手动风量')
      .replace('自動制御復帰', '恢复自动控制')
      .replace('現在', '当前')
    return { title, detail }
  }

  if (title.includes('手動ブレス指揮設定')) title = 'Manual Fan Set'
  else if (title.includes('自動温控曲線に復帰')) title = 'Auto Fan Active'
  else if (title.startsWith('常駐声部停止:')) title = title.replace('常駐声部停止:', 'Down:')
  else if (title.startsWith('常駐声部復帰:')) title = title.replace('常駐声部復帰:', 'Up:')
  else if (title.includes('SoC 高温警戒')) title = 'SoC Overheat Alert'
  else if (title.includes('SoC 温度上昇注意')) title = 'SoC High Temp'
  else if (title.includes('NVMe 高温警戒')) title = 'NVMe Overheat Alert'
  else if (title.includes('NVMe 温度上昇注意')) title = 'NVMe High Temp'
  else if (title.includes('NVMe SMART 0E')) title = 'NVMe 0E Alert'

  detail = detail
    .replace('室内四重奏', 'Quartet')
    .replace('満編八重奏', 'Full Octet')
    .replace('手動風量', 'Manual duty')
    .replace('自動制御復帰', 'Auto curve active')
    .replace('現在', 'now')
  return { title, detail }
}
