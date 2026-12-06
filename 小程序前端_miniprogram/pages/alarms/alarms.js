const api = require('../../utils/api');
const app = getApp();

Page({
  data: {
    alarms: [],
    loading: true,
    refreshing: false,
  },

  onShow() {
    if (!app.globalData.isLoggedIn) {
      wx.redirectTo({ url: '/pages/login/login' });
      return;
    }
    this.loadAlarms();
  },

  async loadAlarms() {
    this.setData({ loading: true });
    try {
      const res = await api.getAlarms(50);
      this.setData({
        alarms: (res.alarms || []).map(a => ({
          ...a,
          timeStr: this.formatTime(a.timestamp),
          isSmsSent: !!a.sms_sent,
          typeLabel: a.alarm_type === 'child_stranding' ? '👶 儿童滞留' : '😴 疲劳驾驶',
          typeClass: a.alarm_type === 'child_stranding' ? 'type-child' : 'type-fatigue',
        })),
        loading: false,
      });
    } catch (err) {
      this.setData({ loading: false });
      wx.showToast({ title: '加载失败', icon: 'none' });
    }
  },

  async onRefresh() {
    this.setData({ refreshing: true });
    await this.loadAlarms();
    this.setData({ refreshing: false });
  },

  formatTime(timestamp) {
    if (!timestamp) return '--';
    // SQLite timestamp 格式: "2024-01-01 12:00:00"
    return timestamp.replace('T', ' ').substring(0, 19);
  },
});
