const api = require('../../utils/api');

Page({
  data: {
    phone: '',
    password: '',
    confirmPassword: '',
    guardianName: '',
    guardianPhone: '',
    loading: false,
    errorMsg: '',
  },

  onPhoneInput(e)       { this.setData({ phone: e.detail.value }); },
  onPasswordInput(e)    { this.setData({ password: e.detail.value }); },
  onConfirmInput(e)     { this.setData({ confirmPassword: e.detail.value }); },
  onGuardianNameInput(e){ this.setData({ guardianName: e.detail.value }); },
  onGuardianPhoneInput(e){ this.setData({ guardianPhone: e.detail.value }); },

  async onRegister() {
    const { phone, password, confirmPassword, guardianName, guardianPhone } = this.data;

    if (!phone || !password) {
      this.setData({ errorMsg: '手机号和密码不能为空' });
      return;
    }
    if (!/^1\d{10}$/.test(phone)) {
      this.setData({ errorMsg: '请输入正确的手机号' });
      return;
    }
    if (password.length < 6) {
      this.setData({ errorMsg: '密码至少6位' });
      return;
    }
    if (password !== confirmPassword) {
      this.setData({ errorMsg: '两次密码不一致' });
      return;
    }
    if (guardianPhone && !/^1\d{10}$/.test(guardianPhone)) {
      this.setData({ errorMsg: '监护人手机号格式不正确' });
      return;
    }

    this.setData({ loading: true, errorMsg: '' });
    try {
      const res = await api.register({
        phone,
        password,
        guardian_name: guardianName,
        guardian_phone: guardianPhone,
      });
      if (res.success) {
        wx.showToast({ title: '注册成功', icon: 'success' });
        setTimeout(() => {
          wx.navigateBack();
        }, 1500);
      } else {
        this.setData({ errorMsg: res.message || '注册失败' });
      }
    } catch (err) {
      if (err && err.message) {
        this.setData({ errorMsg: err.message });
      } else {
        this.setData({ errorMsg: '网络错误，请检查服务器连接' });
      }
    }
    this.setData({ loading: false });
  },
});
