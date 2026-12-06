const app = getApp();

// 演示历史数据
const DEMO_HISTORY = [
  { id: 5, date: '2026-08-06', time: '14:30-15:45', duration: '1h15m', total: 85, attention: 88, head: 82, fatigue: 90, events: 2 },
  { id: 4, date: '2026-08-06', time: '09:10-10:22', duration: '1h12m', total: 91, attention: 95, head: 88, fatigue: 93, events: 0 },
  { id: 3, date: '2026-08-05', time: '17:00-18:30', duration: '1h30m', total: 72, attention: 68, head: 75, fatigue: 78, events: 4 },
  { id: 2, date: '2026-08-05', time: '08:00-08:55', duration: '55m',  total: 94, attention: 96, head: 92, fatigue: 95, events: 0 },
  { id: 1, date: '2026-08-04', time: '16:20-17:50', duration: '1h30m', total: 63, attention: 55, head: 70, fatigue: 68, events: 6 },
];

Page({
  data: {
    historyList: [],
    loading: true,
  },

  onShow() {
    if (!app.globalData.isLoggedIn) {
      wx.redirectTo({ url: '/pages/login/login' });
      return;
    }
    this.loadHistory();
  },

  loadHistory() {
    // 先读本地存储，没有则用演示数据
    const saved = wx.getStorageSync('historyList');
    const list = (saved && saved.length) ? saved : DEMO_HISTORY;
    this.setData({ historyList: list, loading: false });
  },

  getScoreColor(total) {
    if (total >= 90) return '#10b981';
    if (total >= 70) return '#f59e0b';
    return '#ef4444';
  },

  getScoreLabel(total) {
    if (total >= 90) return '优秀';
    if (total >= 70) return '良好';
    return '需改进';
  },
});
