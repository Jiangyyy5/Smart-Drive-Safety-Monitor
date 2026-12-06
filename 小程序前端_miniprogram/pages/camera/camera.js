const app = getApp();

// 驾驶状态配置
const STATE_MAP = {
  neutral:     { text: '正常驾驶', icon: '✅', color: '#10b981' },
  distraction: { text: '注意力分散', icon: '⚠️', color: '#f59e0b' },
  cellphone:   { text: '使用手机',  icon: '📱', color: '#ef4444' },
  microsleep:  { text: '疑似疲劳',  icon: '😴', color: '#dc2626' },
  noface:      { text: '未检测到人脸', icon: '👀', color: '#6b7280' },
  off:         { text: '系统未运行', icon: '⏸️', color: '#6b7280' },
};

// 模拟状态轮换序列（正常为主，偶尔异常）
const STATE_SEQUENCE = [
  { state: 'neutral',     weight: 60 },
  { state: 'distraction', weight: 10 },
  { state: 'cellphone',   weight: 10 },
  { state: 'neutral',     weight: 60 },
  { state: 'microsleep',  weight: 8  },
  { state: 'neutral',     weight: 40 },
  { state: 'distraction', weight: 10 },
  { state: 'neutral',     weight: 50 },
];

Page({
  data: {
    // 视频（双缓冲，避免闪烁黑屏）
    imgA: '',
    imgB: '',
    front: 'A',
    snapshotTimer: null,
    isDemo: false,

    // 驾驶状态
    systemOn: false,
    driverState: 'off',
    stateText: '系统未运行',
    stateIcon: '⏸️',
    stateColor: '#6b7280',

    // 指标
    attention: 0,
    headAngle: 0,
    drivingDuration: '00:00:00',

    // 近期事件
    events: [],

    // 定时器
    demoTimer: null,
    durationTimer: null,
    metricsTimer: null,
    durationSeconds: 0,
  },

  onShow() {
    if (!app.globalData.isLoggedIn) {
      wx.redirectTo({ url: '/pages/login/login' });
      return;
    }
    const isDemo = app.globalData.demoMode;
    this.setData({
      isDemo,
      imgA: isDemo ? '' : this._snapshotUrl(),
      imgB: '',
      front: 'A',
    });
    if (isDemo) {
      this.startDemoSimulation();
    } else {
      this.applySystemStatus(app.globalData.statusData);
      this.startSnapshotRefresh();
    }
  },

  onHide() {
    this.stopSnapshotRefresh();
    this.stopDemoSimulation();
    this.stopDrivingTimer();
  },

  onUnload() {
    this.stopSnapshotRefresh();
    this.stopDemoSimulation();
    this.stopDrivingTimer();
  },

  // ========== 视频（双缓冲，无闪烁） ==========
  _snapshotUrl() {
    return app.getServerUrl() + '/api/snapshot?t=' + Date.now();
  },

  startSnapshotRefresh() {
    this.data.snapshotTimer = setInterval(() => {
      // 当前显示的是 front，把新帧加载到另一张图上，加载完再切换
      if (this.data.front === 'A') {
        this.setData({ imgB: this._snapshotUrl() });
      } else {
        this.setData({ imgA: this._snapshotUrl() });
      }
    }, 200);
  },

  stopSnapshotRefresh() {
    if (this.data.snapshotTimer) {
      clearInterval(this.data.snapshotTimer);
      this.data.snapshotTimer = null;
    }
  },

  onImgALoad() {
    if (this.data.front !== 'A') this.setData({ front: 'A' });
  },

  onImgBLoad() {
    if (this.data.front !== 'B') this.setData({ front: 'B' });
  },

  onImageError() {
    console.log('视频流加载失败，请检查服务器连接');
  },

  // ========== 系统运行状态（真实模式） ==========
  // MQTT 消息到达时由 app.js 调用
  onMqttUpdate() {
    if (!this.data.isDemo) {
      this.applySystemStatus(app.globalData.statusData);
    }
  },

  applySystemStatus(status) {
    const systemOn = !!(status && status.system_on);
    const wasOn = this.data.systemOn;

    this.setData({
      systemOn,
      stateText: systemOn ? '系统已运行' : '系统未运行',
      stateIcon: systemOn ? '✅' : '⏸️',
      stateColor: systemOn ? '#10b981' : '#6b7280',
    });

    if (systemOn) {
      // 系统从「关闭 -> 启动」时重新计时
      if (!wasOn) {
        this.data.durationSeconds = 0;
        this.setData({ drivingDuration: '00:00:00' });
      }
      this.startDrivingTimer();
      this.startMetricsSimulation();
    } else {
      this.stopDrivingTimer();
      this.stopMetricsSimulation();
    }
  },

  startDrivingTimer() {
    if (this.data.durationTimer) return; // 已在计时
    this.data.durationTimer = setInterval(() => {
      this.data.durationSeconds++;
      this.setData({ drivingDuration: this.formatDuration(this.data.durationSeconds) });
    }, 1000);
  },

  stopDrivingTimer() {
    if (this.data.durationTimer) {
      clearInterval(this.data.durationTimer);
      this.data.durationTimer = null;
    }
  },

  // 指标模拟：注意力 / 头部角度
  // - 真实模式：模拟正常驾驶数据（YOLO 未接入前用于展示）
  // - 演示模式：随驾驶状态波动
  startMetricsSimulation() {
    if (this.data.metricsTimer) return; // 已在模拟
    this.data.metricsTimer = setInterval(() => {
      let att, angle;
      if (this.data.isDemo) {
        const baseAtt = this.data.driverState === 'neutral' ? 92 : 65;
        att = Math.min(100, Math.max(30, baseAtt + Math.floor(Math.random() * 16 - 8)));
        angle = this.data.driverState === 'neutral'
          ? (Math.random() * 8 - 4).toFixed(1)
          : (Math.random() * 30 + 5).toFixed(1);
      } else {
        att = 88 + Math.floor(Math.random() * 9); // 注意力 88~96
        angle = (Math.random() * 6).toFixed(1);   // 头部角度 0~6°
      }
      this.setData({ attention: att, headAngle: parseFloat(angle) });
    }, 2000);
  },

  stopMetricsSimulation() {
    if (this.data.metricsTimer) {
      clearInterval(this.data.metricsTimer);
      this.data.metricsTimer = null;
    }
  },

  // ========== 演示模拟 ==========
  startDemoSimulation() {
    // 初始状态
    this.switchState('neutral');
    this.data.durationSeconds = 0;

    // 状态切换定时器：每 6~10 秒切换一次状态
    this.scheduleNextState();

    // 驾驶时长计时器
    this.data.durationTimer = setInterval(() => {
      this.data.durationSeconds++;
      this.setData({ drivingDuration: this.formatDuration(this.data.durationSeconds) });
    }, 1000);

    // 指标模拟（注意力 / 头部角度）
    this.startMetricsSimulation();
  },

  scheduleNextState() {
    // 加权随机选一个状态
    const total = STATE_SEQUENCE.reduce((s, e) => s + e.weight, 0);
    let r = Math.random() * total;
    let picked = STATE_SEQUENCE[0].state;
    for (const entry of STATE_SEQUENCE) {
      r -= entry.weight;
      if (r <= 0) { picked = entry.state; break; }
    }
    // 间隔 6~12 秒
    const delay = 6000 + Math.floor(Math.random() * 6000);
    this.data.demoTimer = setTimeout(() => {
      this.switchState(picked);
      this.scheduleNextState();
    }, delay);
  },

  switchState(newState) {
    const cfg = STATE_MAP[newState] || STATE_MAP.off;
    const wasAbnormal = this.data.driverState !== 'neutral' && this.data.driverState !== 'off';

    this.setData({
      driverState: newState,
      stateText: cfg.text,
      stateIcon: cfg.icon,
      stateColor: cfg.color,
    });

    // 异常状态切换时记录事件
    if (newState !== 'neutral' && newState !== 'off') {
      this.addEvent(newState, cfg);
    } else if (wasAbnormal && newState === 'neutral') {
      this.addEvent('neutral', STATE_MAP.neutral);
    }
  },

  addEvent(state, cfg) {
    const now = new Date();
    const time = `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    const events = this.data.events;
    events.unshift({ state, icon: cfg.icon, text: cfg.text, color: cfg.color, time });
    // 最多保留 20 条
    if (events.length > 20) events.pop();
    this.setData({ events });
  },

  stopDemoSimulation() {
    if (this.data.demoTimer) { clearTimeout(this.data.demoTimer); this.data.demoTimer = null; }
    if (this.data.durationTimer) { clearInterval(this.data.durationTimer); this.data.durationTimer = null; }
    this.stopMetricsSimulation();
  },

  formatDuration(sec) {
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    return `${pad(h)}:${pad(m)}:${pad(s)}`;
  },
});

function pad(n) {
  return String(n).padStart(2, '0');
}
