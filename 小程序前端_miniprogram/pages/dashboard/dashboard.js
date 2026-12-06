// pages/dashboard/dashboard.js
const api = require('../../utils/api');
const app = getApp();

Page({
  data: {
    driverState: 'off',
    driverMessage: '--',
    driverColor: '#666',
    systemOn: false,
    temperature: '--',
    humidity: '--',
    co2: '--',
    lightValue: '--',
    isNight: false,
    hasAlarm: false,
    latestAlarm: null,
    pollingTimer: null,

    // 连接状态: 'connecting' | 'mqtt' | 'http' | 'offline'
    connectionMode: 'connecting',
    mqttStatusText: '正在连接云端...',
    mqttErrorText: '',

    // 驾驶评分
    hasScore: false,
    scoreTotal: 0,
    scoreAttention: 0,
    scoreHead: 0,
    scoreFatigue: 0,
  },

  onShow() {
    if (!app.globalData.isLoggedIn) {
      wx.redirectTo({ url: '/pages/login/login' });
      return;
    }
    this.loadScore();
    this.startDataFlow();
  },

  onHide() {
    this.stopPolling();
  },

  onUnload() {
    this.stopPolling();
  },

  // ========== 数据通道选择 ==========
  startDataFlow() {
    this.stopPolling();

    // 演示模式直接走模拟数据
    if (app.globalData.demoMode) {
      this.setData({ connectionMode: 'http', mqttStatusText: '' });
      this.fetchData();
      this.data.pollingTimer = setInterval(() => this.fetchData(), 2000);
      return;
    }

    // 先看 MQTT 是否已经连上
    if (app.globalData.mqttConnected) {
      this._switchToMqtt();
      return;
    }

    // MQTT 还没连上 → 显示 connecting，等 MQTT 就绪
    this.setData({ connectionMode: 'connecting', mqttStatusText: '正在连接云端...' });

    // 每 500ms 检查 MQTT 是否就绪，最多等 10 秒
    let waits = 0;
    const checkTimer = setInterval(() => {
      waits++;
      if (app.globalData.mqttConnected) {
        clearInterval(checkTimer);
        this._switchToMqtt();
        return;
      }
      if (waits >= 20) {
        // 10秒还没连上 → 降级 HTTP，带上错误原因
        clearInterval(checkTimer);
        const errMsg = app.globalData.mqttError || 'MQTT连接超时(10s)';
        console.warn('[Dashboard] MQTT 超时，降级 HTTP:', errMsg);
        this.setData({ connectionMode: 'http', mqttStatusText: '', mqttErrorText: errMsg });
        this.fetchData();
        this.data.pollingTimer = setInterval(() => {
          this.fetchData();
          // MQTT 恢复时切过去
          if (app.globalData.mqttConnected) {
            this._switchToMqtt();
          }
        }, 2000);
      }
    }, 500);
  },

  _switchToMqtt() {
    this.stopPolling();
    this.setData({ connectionMode: 'mqtt', mqttStatusText: '', mqttErrorText: '' });
    console.log('[Dashboard] 切换到 MQTT 模式');

    // 立即从缓存读取
    this._applySensorData(app.globalData.sensorData);
    this._applyStatusData(app.globalData.statusData);
    this._applyAlarmData(app.globalData.alarmData);

    // 定期检查 MQTT 是否断开，断开后切 HTTP
    this.data.pollingTimer = setInterval(() => {
      if (!app.globalData.mqttConnected) {
        console.log('[Dashboard] MQTT 断开，降级 HTTP');
        this.setData({ connectionMode: 'http', mqttStatusText: '' });
        this.fetchData();
        this.data.pollingTimer = setInterval(() => {
          this.fetchData();
          if (app.globalData.mqttConnected) {
            this._switchToMqtt();
          }
        }, 2000);
      }
    }, 3000);
  },

  // MQTT 消息到达时由 app.js 调用
  onMqttUpdate() {
    this._applySensorData(app.globalData.sensorData);
    this._applyStatusData(app.globalData.statusData);
    this._applyAlarmData(app.globalData.alarmData);

    // 如果还在 connecting 状态，收到数据说明 MQTT 通了
    if (this.data.connectionMode === 'connecting') {
      this.setData({ connectionMode: 'mqtt', mqttStatusText: '' });
    }
  },

  // ========== 数据应用 ==========
  _applySensorData(sensors) {
    if (!sensors || Object.keys(sensors).length === 0) return;
    const lightVal = sensors.light_value;
    const lightDisplay = (lightVal !== undefined && lightVal !== null)
      ? Number(lightVal).toFixed(1) + '%'
      : '--';
    const isNight = (lightVal !== undefined && lightVal !== null)
      ? Number(lightVal) < 60
      : false;

    this.setData({
      temperature: sensors.temperature != null ? Number(sensors.temperature).toFixed(1) : '--',
      humidity: sensors.humidity != null ? Number(sensors.humidity).toFixed(1) : '--',
      co2: sensors.co2 != null ? sensors.co2 : '--',
      lightValue: lightDisplay,
      isNight: isNight,
    });
  },

  _applyStatusData(status) {
    if (!status || Object.keys(status).length === 0) return;
    this.setData({
      driverState: status.driver_state || 'off',
      driverMessage: status.driver_message || this.getStateText(status.driver_state),
      driverColor: status.driver_color || '#666',
      systemOn: status.system_on || false,
    });
  },

  _applyAlarmData(alarmData) {
    if (!alarmData || !alarmData.alarm) return;
    this.setData({
      hasAlarm: alarmData.has_alarm,
      latestAlarm: alarmData.alarm,
    });
  },

  stopPolling() {
    if (this.data.pollingTimer) {
      clearInterval(this.data.pollingTimer);
      this.data.pollingTimer = null;
    }
  },

  // ========== HTTP 降级 ==========
  async fetchData() {
    try {
      const [status, sensors, alarm] = await Promise.all([
        api.getStatus(),
        api.getSensors(),
        api.getLatestAlarm(),
      ]);

      const prevSystemOn = this.data.systemOn;
      const newSystemOn = status.system_on;

      this._applySensorData(sensors);
      this._applyStatusData(status);
      this._applyAlarmData(alarm);

      if (prevSystemOn && !newSystemOn) {
        this.onTripEnd();
      }

      if (alarm.has_alarm && alarm.alarm) {
        this.showAlarmPopup(alarm.alarm);
      }
    } catch (err) {
      console.error('[Dashboard] HTTP 获取失败:', err);
      if (this.data.connectionMode === 'http') {
        this.setData({ mqttStatusText: '树莓派无响应' });
      }
    }
  },

  // ========== 驾驶评分 ==========
  loadScore() {
    const saved = wx.getStorageSync('lastScore');
    if (saved) {
      this.setData({
        hasScore: true,
        scoreTotal: saved.total,
        scoreAttention: saved.attention,
        scoreHead: saved.head,
        scoreFatigue: saved.fatigue,
      });
    } else {
      this.setData({ hasScore: false });
    }
  },

  onTripEnd() {
    const score = { total: 85, attention: 88, head: 82, fatigue: 90 };
    wx.setStorageSync('lastScore', score);
    this.setData({
      hasScore: true,
      scoreTotal: score.total,
      scoreAttention: score.attention,
      scoreHead: score.head,
      scoreFatigue: score.fatigue,
    });
  },

  getStateText(state) {
    const map = {
      'off': '系统已关闭',
      'noface': '未检测到人脸',
      'neutral': '正常驾驶，请保持',
      'distraction': '请集中注意力！',
      'cellphone': '请勿使用手机！',
      'microsleep': '⚠ 请立即休息！',
    };
    return map[state] || '--';
  },

  showAlarmPopup(alarm) {
    wx.showModal({
      title: '⚠️ 儿童滞留警报！',
      content: alarm.message || '检测到车内可能有儿童滞留，请立即查看！',
      confirmText: '我知道了',
      confirmColor: '#ef4444',
      showCancel: false,
    });
  },

  onConnTap() {
    const err = app.globalData.mqttError || this.data.mqttErrorText || '未知错误';
    wx.showModal({
      title: '连接状态',
      content: '当前模式: ' + this.data.connectionMode + '\nMQTT: ' + (app.globalData.mqttConnected ? '已连接' : '未连接') + '\n错误: ' + err,
      showCancel: false,
    });
  },

  goCamera() {
    wx.switchTab({ url: '/pages/camera/camera' });
  },

  goHistory() {
    wx.switchTab({ url: '/pages/history/history' });
  },
});
