// app.js - 小程序入口
const MqttClient = require('./utils/mqtt');

// 儿童滞留报警阈值（温度 / CO2 任一超标即触发）
const STRANDING_THRESHOLDS = {
  tempHigh: 32.0,      // 温度上限 °C
  co2High: 1500,       // CO2 浓度上限 ppm
};

App({
  globalData: {
    userInfo: null,
    isLoggedIn: false,
    serverUrl: 'http://192.168.137.226:5001', // 修改为树莓派 IP（树莓派 Flask 跑在 5001 端口）
    demoMode: false, // 演示模式：true=使用模拟数据不连服务器，false=连接真实树莓派
    mqttClient: null, // MQTT 远程连接实例
    mqttConnected: false, // MQTT 是否已连接
    sensorData: { // 最新传感器数据缓存
      temperature: 0,
      humidity: 0,
      co2: 0,
      light_value: 0,
      is_night: false,
    },
    statusData: { // 最新系统状态缓存
      system_on: false,
      driver_state: 'off',
      driver_message: '',
      driver_color: null,
    },
    alarmData: { // 最新报警
      has_alarm: false,
      alarm: null,
    },
    mqttError: '', // MQTT 最近一次错误信息
    strandingAlarmActive: false, // 儿童滞留报警是否已触发（边沿触发，防重复弹窗）
  },

  onLaunch() {
    // 检查本地登录状态
    const user = wx.getStorageSync('user');
    if (user) {
      this.globalData.userInfo = user;
      this.globalData.isLoggedIn = true;
    }

    // 初始化 MQTT 远程连接（非演示模式下）
    if (!this.globalData.demoMode) {
      this.initMqtt();
    }
  },

  // 初始化 MQTT 连接
  initMqtt() {
    const mqtt = new MqttClient({
      broker: 's0814e1e.ala.cn-hangzhou.emqxsl.cn',
      port: 8084,
      clientId: 'wx-' + Date.now(),
      username: 'YOUR_MQTT_USERNAME',
      password: 'YOUR_MQTT_PASSWORD',
      onMessage: (topic, payload) => {
        this._handleMqttMessage(topic, payload);
      },
      onConnected: () => {
        console.log('[App] MQTT 已连接，订阅车载话题');
        this.globalData.mqttConnected = true;
        // 订阅该车辆的所有话题
        mqtt.subscribe(['car/car-001/sensors', 'car/car-001/status', 'car/car-001/alarm']);
      },
      onDisconnected: () => {
        console.log('[App] MQTT 断开');
        this.globalData.mqttConnected = false;
      },
      onError: (msg) => {
        console.error('[App] MQTT 错误:', msg);
        this.globalData.mqttError = msg;
      },
    });

    this.globalData.mqttClient = mqtt;
    mqtt.connect();
  },

  // 处理收到的 MQTT 消息
  _handleMqttMessage(topic, payload) {
    try {
      const data = JSON.parse(payload);

      if (topic.endsWith('/sensors')) {
        this.globalData.sensorData = data;
      } else if (topic.endsWith('/status')) {
        this.globalData.statusData = data;
      } else if (topic.endsWith('/alarm')) {
        this.globalData.alarmData = data;
        // 报警触发弹窗
        if (data.has_alarm && data.alarm) {
          this._showAlarmPopup(data.alarm);
        }
      }

      // 儿童滞留阈值检测（系统运行时，温湿度/CO2 超标弹窗）
      this._checkStrandingAlarm();

      // 通知当前页面更新
      const pages = getCurrentPages();
      const currentPage = pages[pages.length - 1];
      if (currentPage && currentPage.onMqttUpdate) {
        currentPage.onMqttUpdate();
      }
    } catch (e) {
      console.error('[App] MQTT 消息解析失败:', e);
    }
  },

  // 儿童滞留阈值检测：系统运行时，温湿度/CO2 超标则弹窗报警
  _checkStrandingAlarm() {
    const { sensorData, statusData } = this.globalData;

    // 系统未运行时（未开启/停车）不触发此检测，同时复位报警状态
    if (!statusData || !statusData.system_on) {
      this.globalData.strandingAlarmActive = false;
      return;
    }

    const t = Number(sensorData.temperature);
    const c = Number(sensorData.co2);

    // 0 / null / undefined 视为“暂无数据”，跳过
    const reasons = [];
    if (t && t > STRANDING_THRESHOLDS.tempHigh) {
      reasons.push('温度过高' + t.toFixed(1) + '°C');
    }
    if (c && c > STRANDING_THRESHOLDS.co2High) {
      reasons.push('CO₂浓度过高' + c + 'ppm');
    }

    if (reasons.length > 0) {
      // 边沿触发：条件首次满足时弹一次，条件消失后复位，避免每 2 秒弹一次
      if (!this.globalData.strandingAlarmActive) {
        this.globalData.strandingAlarmActive = true;
        const message = '车内环境异常（' + reasons.join('、') + '），可能有儿童滞留，请立即查看！';
        this._showAlarmPopup({ message: message });
        // 同步写入树莓派数据库，出现在「报警记录」页
        this._reportAlarm(message);
      }
    } else {
      this.globalData.strandingAlarmActive = false;
    }
  },

  // 报警弹窗
  _showAlarmPopup(alarm) {
    wx.showModal({
      title: '⚠️ 儿童滞留警报！',
      content: alarm.message || '检测到车内可能有儿童滞留，请立即查看！',
      confirmText: '我知道了',
      confirmColor: '#ef4444',
      showCancel: false,
    });
  },

  // 将报警上报到树莓派，写入「报警记录」（静默，不阻塞弹窗）
  _reportAlarm(message) {
    try {
      wx.request({
        url: this.getServerUrl() + '/api/alarms/report',
        method: 'POST',
        data: { alarm_type: 'child_stranding', message: message },
        header: { 'Content-Type': 'application/json' },
        success: () => {},
        fail: (err) => console.warn('[App] 报警上报失败:', err),
      });
    } catch (e) {
      console.warn('[App] 报警上报异常:', e);
    }
  },

  // 获取服务器地址（可在设置页修改）
  getServerUrl() {
    const saved = wx.getStorageSync('serverUrl');
    return saved || this.globalData.serverUrl;
  },
});
