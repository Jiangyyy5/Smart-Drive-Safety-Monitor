const app = getApp();
const api = require('../../utils/api');

// 关系选项
const RELATION_OPTS = ['配偶', '父亲', '母亲', '子女', '兄弟', '姐妹', '朋友', '其他'];

// 手机号脱敏：保留前3后4，中间4位用*代替  13812345678 → 138****5678
function maskPhone(phone) {
  if (!phone || phone === '未填写') return phone;
  return phone.replace(/(\d{3})\d{4}(\d{4})/, '$1****$2');
}

Page({
  data: {
    userInfo: null,
    isLoggedIn: false,
    phoneDisplay: '',
    rawPhone: '',
    userId: null,
    familyMembers: [],

    // 家庭成员弹窗
    showFamilyDialog: false,
    newMember: { name: '', relation: '配偶', phone: '' },
    relationIndex: 0,
    relationOpts: RELATION_OPTS,
  },

  noop() {},

  onShow() {
    const user = wx.getStorageSync('user') || app.globalData.userInfo;
    const phone = (user && user.phone) ? user.phone : '';
    const userId = (user && user.id) ? user.id : null;
    this.setData({
      isLoggedIn: app.globalData.isLoggedIn,
      userInfo: user,
      userId: userId,
      rawPhone: phone,
      phoneDisplay: phone ? phone.replace(/(\d{3})\d{4}(\d{4})/, '$1****$2') : '未绑定',
    });
    this.loadFamily();
  },

  // ===== 家庭成员 =====
  async loadFamily() {
    const { userId } = this.data;
    if (!userId) return;
    try {
      const res = await api.getFamilyMembers(userId);
      if (res.success) {
        const masked = (res.family_members || []).map(m => ({ ...m, phone: maskPhone(m.phone) }));
        this.setData({ familyMembers: masked });
      }
    } catch (err) {
      console.error('加载家庭成员失败:', err);
    }
  },

  onAddMember() {
    this.setData({
      showFamilyDialog: true,
      newMember: { name: '', relation: '', phone: '' },
      relationIndex: 0,
    });
  },

  onMemberNameInput(e)  { this.setData({ 'newMember.name': e.detail.value }); },
  onMemberPhoneInput(e) { this.setData({ 'newMember.phone': e.detail.value }); },

  onRelationChange(e) {
    const idx = parseInt(e.detail.value);
    this.setData({
      relationIndex: idx,
      'newMember.relation': RELATION_OPTS[idx],
    });
  },

  async onConfirmAddMember() {
    const member = this.data.newMember;
    const { userId } = this.data;
    if (!member.name) {
      wx.showToast({ title: '请填写姓名', icon: 'none' });
      return;
    }
    if (!userId) {
      wx.showToast({ title: '请先登录', icon: 'none' });
      return;
    }
    const finalRelation = member.relation || RELATION_OPTS[0];
    const rawPhone = member.phone || '';
    try {
      const res = await api.addFamilyMember({
        user_id: userId,
        name: member.name,
        relation: finalRelation,
        phone: rawPhone,
      });
      if (res.success) {
        // 重新加载列表，保证与服务端一致
        await this.loadFamily();
        this.setData({ showFamilyDialog: false });
        wx.showToast({ title: '添加成功', icon: 'success' });
      } else {
        wx.showToast({ title: res.message || '添加失败', icon: 'none' });
      }
    } catch (err) {
      wx.showToast({ title: '网络错误', icon: 'none' });
    }
  },

  onCancelAddMember() {
    this.setData({ showFamilyDialog: false });
  },

  onDeleteMember(e) {
    const id = e.currentTarget.dataset.id;
    const { userId } = this.data;
    wx.showModal({
      title: '确认删除',
      content: '确定要删除该家庭成员吗？',
      confirmColor: '#ef4444',
      success: async (res) => {
        if (res.confirm) {
          try {
            const result = await api.deleteFamilyMember(id, userId);
            if (result.success) {
              await this.loadFamily();
              wx.showToast({ title: '已删除', icon: 'success' });
            } else {
              wx.showToast({ title: '删除失败', icon: 'none' });
            }
          } catch (err) {
            wx.showToast({ title: '网络错误', icon: 'none' });
          }
        }
      },
    });
  },

  // ===== 退出登录 =====
  onLogout() {
    wx.showModal({
      title: '退出登录',
      content: '确定要退出当前账户吗？',
      confirmColor: '#ef4444',
      success: (res) => {
        if (res.confirm) {
          wx.removeStorageSync('user');
          wx.removeStorageSync('lastScore');
          app.globalData.userInfo = null;
          app.globalData.isLoggedIn = false;
          wx.reLaunch({ url: '/pages/login/login' });
        }
      },
    });
  },

  // ===== 关于 =====
  onAbout() {
    wx.showModal({
      title: '关于',
      content: '智能驾驶安全监测系统 v1.0\n基于AI视觉的驾驶员行为监测与儿童滞留检测方案',
      showCancel: false,
      confirmText: '知道了',
    });
  },
});
