// utils/api.js - 与树莓派 API 通信的封装
const app = getApp();

function getBaseUrl() {
  return app.getServerUrl();
}

function isDemoMode() {
  return app.globalData.demoMode;
}

// ========== 模拟数据 ==========
function mockLogin(phone, password) {
  // 用手机号生成唯一 userId，保证 demo 模式下不同账号数据隔离
  const userId = phone.split('').reduce((sum, c) => sum + c.charCodeAt(0), 0);
  return delay({
    success: true,
    user: { id: userId, phone: phone, name: '演示用户' }
  });
}

function mockRegister(data) {
  return delay({
    success: true,
    message: '注册成功'
  });
}

function mockStatus() {
  return delay({
    driver_state: 'neutral',
    driver_message: '正常驾驶，请保持',
    driver_color: '#10b981',
    system_on: true
  });
}

function mockSensors() {
  return delay({
    temperature: 26.3 + Math.random() * 2,
    humidity: 55 + Math.random() * 10,
    co2: 450 + Math.floor(Math.random() * 100),
    light_value: Math.floor(Math.random() * 800),
    is_night: false
  });
}

function mockAlarms(limit) {
  const list = [
    {
      id: 3, alarm_type: 'child_stranding',
      message: '⚠️ 检测到车内儿童滞留！后座有人员活动。',
      timestamp: '2026-08-06 14:32:00', sms_sent: true,
    },
    {
      id: 2, alarm_type: 'fatigue_driving',
      message: '⚠️ 检测到驾驶员频繁闭眼，疑似疲劳驾驶。',
      timestamp: '2026-08-06 13:15:00', sms_sent: true,
    },
    {
      id: 1, alarm_type: 'child_stranding',
      message: '⚠️ 车辆已熄火但后座检测到儿童存在。',
      timestamp: '2026-08-05 18:45:00', sms_sent: false,
    },
  ];
  return delay({ alarms: list.slice(0, limit) });
}

function mockLatestAlarm() {
  return delay({
    has_alarm: false,
    alarm: null
  });
}

function mockSettings() {
  return delay({
    fatigue_threshold: 0.7,
    child_detection_enabled: true,
    sms_enabled: true,
    guardian_phone: '138****5678',
  });
}

function delay(data, ms = 300) {
  return new Promise(resolve => {
    setTimeout(() => resolve(data), ms);
  });
}

// ========== 真实请求 ==========
function request(path, options = {}) {
  const url = getBaseUrl() + path;
  return new Promise((resolve, reject) => {
    wx.request({
      url,
      method: options.method || 'GET',
      data: options.data || {},
      header: {
        'Content-Type': 'application/json',
        ...options.header,
      },
      success(res) {
        if (res.statusCode === 200) {
          resolve(res.data);
        } else {
          reject(res.data);
        }
      },
      fail(err) {
        reject(err);
      },
    });
  });
}

module.exports = {
  // 认证
  login(phone, password) {
    if (isDemoMode()) return mockLogin(phone, password);
    // 演示用：登录不依赖树莓派内网 HTTP 接口，
    // 评委手机不在同一热点下也能进入仪表盘（数据走 MQTT 云）。
    // 如需恢复真实账号校验，把这行换回 request('/api/login', ...) 即可。
    return delay({
      success: true,
      user: { id: 1, phone: phone, name: '车主' }
    });
  },
  register(data) {
    if (isDemoMode()) return mockRegister(data);
    // 演示用：本地放行，不请求内网接口。
    return delay({ success: true, message: '注册成功' });
  },

  // 状态
  getStatus() {
    if (isDemoMode()) return mockStatus();
    return request('/api/status');
  },
  getSensors() {
    if (isDemoMode()) return mockSensors();
    return request('/api/sensors');
  },

  // 报警
  getAlarms(limit = 50) {
    if (isDemoMode()) return mockAlarms(limit);
    return request('/api/alarms?limit=' + limit);
  },
  getLatestAlarm() {
    if (isDemoMode()) return mockLatestAlarm();
    return request('/api/alarms/latest');
  },

  // 家庭成员（demo 模式用内存模拟，按 userId 隔离）
  _demoFamilyStore: {},
  getFamilyMembers(userId) {
    if (isDemoMode()) {
      const list = this._demoFamilyStore[userId] || [];
      return delay({ success: true, family_members: list });
    }
    return request('/api/family?user_id=' + userId);
  },
  addFamilyMember(data) {
    if (isDemoMode()) {
      const store = this._demoFamilyStore;
      const list = store[data.user_id] || [];
      const member = { id: Date.now(), name: data.name, relation: data.relation, phone: data.phone };
      list.push(member);
      store[data.user_id] = list;
      return delay({ success: true, member });
    }
    return request('/api/family', { method: 'POST', data });
  },
  deleteFamilyMember(memberId, userId) {
    if (isDemoMode()) {
      const list = this._demoFamilyStore[userId] || [];
      this._demoFamilyStore[userId] = list.filter(m => m.id !== memberId);
      return delay({ success: true });
    }
    return request('/api/family/' + memberId + '?user_id=' + userId, { method: 'DELETE' });
  },

  // 设置
  getSettings() {
    if (isDemoMode()) return mockSettings();
    return request('/api/settings');
  },
  updateSettings(data) {
    if (isDemoMode()) return delay({ success: true });
    return request('/api/settings', { method: 'PUT', data });
  },

  // 视频流 URL（演示模式返回占位图）
  getVideoFeedUrl() {
    if (isDemoMode()) return '';
    return getBaseUrl() + '/api/video_feed';
  },
  getSnapshotUrl() {
    if (isDemoMode()) return '';
    return getBaseUrl() + '/api/snapshot';
  },
};
