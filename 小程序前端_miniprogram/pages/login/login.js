const api = require('../../utils/api');
const app = getApp();

Page({
  data: {
    phone: '',
    password: '',
    loading: false,
    errorMsg: '',
  },

  onLoad() {
    // 如果已登录，直接跳转仪表盘
    if (app.globalData.isLoggedIn) {
      wx.switchTab({ url: '/pages/dashboard/dashboard' });
    }
  },

  onPhoneInput(e) { this.setData({ phone: e.detail.value, errorMsg: '' }); },
  onPasswordInput(e) { this.setData({ password: e.detail.value, errorMsg: '' }); },

  async onLogin() {
    const { phone, password } = this.data;
    if (!phone || !password) {
      this.setData({ errorMsg: '请输入手机号和密码' });
      return;
    }
    if (!/^1\d{10}$/.test(phone)) {
      this.setData({ errorMsg: '请输入正确的手机号' });
      return;
    }

    this.setData({ loading: true, errorMsg: '' });
    try {
      const res = await api.login(phone, password);
      if (res.success) {
        wx.setStorageSync('user', res.user);
        app.globalData.userInfo = res.user;
        app.globalData.isLoggedIn = true;
        wx.showToast({ title: '登录成功', icon: 'success' });
        setTimeout(() => {
          wx.switchTab({ url: '/pages/dashboard/dashboard' });
        }, 1000);
      } else {
        this.setData({ errorMsg: res.message || '登录失败' });
      }
    } catch (err) {
      // 区分服务器返回的错误和网络错误
      if (err && err.message) {
        this.setData({ errorMsg: err.message });
      } else {
        this.setData({ errorMsg: '网络错误，请检查服务器连接' });
      }
    }
    this.setData({ loading: false });
  },

  goRegister() {
    wx.navigateTo({ url: '/pages/register/register' });
  },
});
