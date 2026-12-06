// utils/mqtt.js — 微信小程序 MQTT over WebSocket 客户端

var PACKET_TYPE = { CONNECT: 1, CONNACK: 2, PUBLISH: 3, SUBSCRIBE: 8, SUBACK: 9, PINGREQ: 12, PINGRESP: 13, DISCONNECT: 14 };

function encodeLength(len) {
  var bytes = [];
  do {
    var d = len % 128;
    len = Math.floor(len / 128);
    if (len > 0) d = d | 0x80;
    bytes.push(d);
  } while (len > 0);
  return bytes;
}

function decodeLength(buf, offset) {
  var len = 0, multiplier = 1, bytes = 0, digit;
  do {
    if (offset + bytes >= buf.length) return [null, 0];
    digit = buf[offset + bytes];
    len += (digit & 127) * multiplier;
    multiplier *= 128;
    bytes++;
  } while ((digit & 128) !== 0);
  return [len, bytes];
}

// 将字符串编码为 UTF-8 字节数组（MQTT 协议要求 UTF-8，而非 UTF-16）
function strBytes(s) {
  var b = [];
  for (var i = 0; i < s.length; i++) {
    var code = s.charCodeAt(i);
    if (code < 0x80) {
      b.push(code);
    } else if (code < 0x800) {
      b.push(0xC0 | (code >> 6), 0x80 | (code & 0x3F));
    } else if (code >= 0xD800 && code <= 0xDBFF) {
      // 代理对（4 字节字符）
      var next = s.charCodeAt(i + 1);
      var cp = 0x10000 + ((code - 0xD800) << 10) + (next - 0xDC00);
      b.push(0xF0 | (cp >> 18), 0x80 | ((cp >> 12) & 0x3F), 0x80 | ((cp >> 6) & 0x3F), 0x80 | (cp & 0x3F));
      i++;
    } else {
      b.push(0xE0 | (code >> 12), 0x80 | ((code >> 6) & 0x3F), 0x80 | (code & 0x3F));
    }
  }
  return b;
}

// 将 UTF-8 字节数组解码为字符串（strBytes 的逆操作，MQTT 协议要求 UTF-8）
function bytesToStr(bytes) {
  var out = '';
  var i = 0;
  while (i < bytes.length) {
    var b = bytes[i];
    var codePoint;
    var extra;
    if (b < 0x80) {
      codePoint = b;
      extra = 0;
    } else if ((b & 0xE0) === 0xC0) {
      codePoint = b & 0x1F;
      extra = 1;
    } else if ((b & 0xF0) === 0xE0) {
      codePoint = b & 0x0F;
      extra = 2;
    } else {
      codePoint = b & 0x07;
      extra = 3;
    }
    for (var k = 1; k <= extra; k++) {
      codePoint = (codePoint << 6) | (bytes[i + k] & 0x3F);
    }
    i += extra + 1;
    if (codePoint > 0xFFFF) {
      codePoint -= 0x10000;
      out += String.fromCharCode(0xD800 + (codePoint >> 10), 0xDC00 + (codePoint & 0x3FF));
    } else {
      out += String.fromCharCode(codePoint);
    }
  }
  return out;
}

// 构建 MQTT 3.1.1 CONNECT 报文（不使用 TextEncoder/TextDecoder，兼容性更好）
function buildConnect(clientId, username, password) {
  var payload = [];

  // Protocol Name: "MQTT"
  payload.push(0, 4, 77, 81, 84, 84);  // 0x00 0x04 'M' 'Q' 'T' 'T'
  // Protocol Level: 4
  payload.push(4);
  // Connect Flags: username(0x80) | password(0x40) | CleanSession(0x02)
  var flag = 0x02;
  if (username) flag |= 0x80;
  if (password) flag |= 0x40;
  payload.push(flag);
  // Keep Alive: 60s
  payload.push(0, 60);

  // 追加一个 MQTT 字符串字段（2 字节长度前缀 + UTF-8 字节）
  function pushStr(s) {
    var bytes = strBytes(s);
    payload.push(bytes.length >> 8, bytes.length & 0xFF);
    for (var i = 0; i < bytes.length; i++) payload.push(bytes[i]);
  }

  // Client ID
  pushStr(clientId);
  // Username
  if (username) pushStr(username);
  // Password
  if (password) pushStr(password);

  var typeByte = PACKET_TYPE.CONNECT << 4;
  var lenBytes = encodeLength(payload.length);
  return new Uint8Array([typeByte].concat(lenBytes).concat(payload)).buffer;
}

function buildSubscribe(packetId, topics) {
  var payload = [];
  for (var t = 0; t < topics.length; t++) {
    var topic = topics[t];
    var b = [];
    for (var i = 0; i < topic.length; i++) b.push(topic.charCodeAt(i));
    payload.push(b.length >> 8, b.length & 0xFF);
    payload = payload.concat(b);
    payload.push(0); // QoS 0
  }
  var typeByte = (PACKET_TYPE.SUBSCRIBE << 4) | 0x02;
  var all = [packetId >> 8, packetId & 0xFF].concat(payload);
  var lenBytes = encodeLength(all.length);
  return new Uint8Array([typeByte].concat(lenBytes).concat(all)).buffer;
}

function buildPingReq() {
  return new Uint8Array([(PACKET_TYPE.PINGREQ << 4), 0]).buffer;
}

// ========== MqttClient ==========

function MqttClient(options) {
  this._broker = options.broker;
  this._port = options.port;
  this._pathIdx = 0;
  this._paths = ['/mqtt', '/', '/ws'];  // 依次尝试
  this._clientId = options.clientId || 'wx-' + Date.now();
  this._username = options.username || '';
  this._password = options.password || '';
  this._onMessage = options.onMessage || function () {};
  this._onConnected = options.onConnected || function () {};
  this._onDisconnected = options.onDisconnected || function () {};
  this._onError = options.onError || function (msg) { console.error('[MQTT]', msg); };
  this._task = null;
  this._connected = false;
  this._pingTimer = null;
  this._reconnectTimer = null;
  this._packetId = 1;
  this._connTimeout = null;
}

MqttClient.prototype.connect = function () {
  var self = this;
  self._pathIdx = 0;
  self._tryNextPath();
};

MqttClient.prototype._tryNextPath = function () {
  var self = this;
  if (self._pathIdx >= self._paths.length) {
    // 所有路径都试过了，5秒后从第一个重新开始
    console.error('[MQTT] 所有路径均失败，5秒后重试');
    self._onError('所有WebSocket路径均失败');
    self._scheduleReconnect();
    return;
  }
  var path = self._paths[self._pathIdx++];
  var url = 'wss://' + self._broker + ':' + self._port + path;
  console.log('[MQTT] 尝试连接:', url);
  self._doConnect(url);
};

MqttClient.prototype._doConnect = function (url) {
  var self = this;
  if (self._task) {
    try { self._task.close(); } catch (e) {}
    self._task = null;
  }

  var task = wx.connectSocket({ url: url, protocols: ['mqtt'] });
  self._task = task;

  // 连接超时：8 秒没连上就试下一个路径
  self._connTimeout = setTimeout(function () {
    console.warn('[MQTT] WebSocket 连接超时');
    self._onError('WebSocket连接超时');
    try { task.close(); } catch (e) {}
    self._tryNextPath();
  }, 8000);

  task.onOpen(function () {
    clearTimeout(self._connTimeout);
    console.log('[MQTT] WebSocket 已打开, 发送 CONNECT');
    try {
      var pkt = buildConnect(self._clientId, self._username, self._password);
      task.send({ data: pkt });
    } catch (e) {
      console.error('[MQTT] 发送 CONNECT 失败:', e);
      self._onError('CONNECT发送失败');
      self._tryNextPath();
    }
  });

  task.onMessage(function (res) {
    try {
      self._handlePacket(new Uint8Array(res.data));
    } catch (e) {
      console.error('[MQTT] 解析消息失败:', e);
    }
  });

  task.onClose(function (res) {
    clearTimeout(self._connTimeout);
    self._connected = false;
    self._stopPing();
    console.log('[MQTT] WebSocket 关闭, code=' + res.code + ' reason=' + (res.reason || '(空)'));
    // 1000=正常关闭也可能是服务器拒绝，无论如何都重试
    self._onError('WebSocket关闭 code=' + res.code);
    self._onDisconnected();
    self._scheduleReconnect();
  });

  task.onError(function (err) {
    clearTimeout(self._connTimeout);
    self._connected = false;
    self._stopPing();
    console.error('[MQTT] WebSocket 错误:', JSON.stringify(err));
    self._onError('WebSocket错误');
    // 不在这里直接试下一个路径，因为 onClose 会紧随触发
  });
};

MqttClient.prototype._handlePacket = function (buf) {
  var self = this;
  if (buf.length < 2) return;
  var type = buf[0] >> 4;
  var decoded = decodeLength(buf, 1);
  var remLen = decoded[0];
  if (remLen === null) return;
  var headerLen = 1 + decoded[1];

  if (type === PACKET_TYPE.CONNACK) {
    var rc = buf.length > headerLen + 1 ? buf[headerLen + 1] : -1;
    if (rc === 0) {
      console.log('[MQTT] CONNACK 成功 ✅ 已连接 EMQX');
      self._connected = true;
      self._startPing();
      self._clearReconnect();
      self._pathIdx = self._paths.length; // 停止尝试其他路径
      self._onConnected();
    } else {
      console.error('[MQTT] CONNACK 拒绝, rc=' + rc);
      var errMap = { 1: '协议版本不支持', 2: 'ClientID被拒', 3: '服务不可用', 4: '用户名或密码错误', 5: '未授权' };
      self._onError('MQTT认证失败: ' + (errMap[rc] || ('rc=' + rc)));
    }
  } else if (type === PACKET_TYPE.PUBLISH) {
    var qos = (buf[0] >> 1) & 0x03;
    var pos = headerLen;
    if (pos + 2 > buf.length) return;
    var tLen = buf[pos] * 256 + buf[pos + 1];
    pos += 2;
    if (pos + tLen > buf.length) return;
    var topic = bytesToStr(buf.subarray(pos, pos + tLen));
    pos += tLen;
    if (qos > 0 && pos + 2 <= buf.length) pos += 2;
    var payload = bytesToStr(buf.subarray(pos));
    console.log('[MQTT] 收到:', topic);
    self._onMessage(topic, payload);
  } else if (type === PACKET_TYPE.SUBACK) {
    console.log('[MQTT] SUBACK 订阅成功');
  } else if (type === PACKET_TYPE.PINGRESP) {
    // 心跳响应，静默
  }
};

MqttClient.prototype.subscribe = function (topics) {
  var self = this;
  if (!self._connected || !self._task) {
    console.warn('[MQTT] 未连接，跳过订阅');
    return;
  }
  var pktId = self._packetId++;
  var pkt = buildSubscribe(pktId, topics);
  self._task.send({ data: pkt });
  console.log('[MQTT] 已发送订阅:', topics);
};

MqttClient.prototype._startPing = function () {
  var self = this;
  self._stopPing();
  self._pingTimer = setInterval(function () {
    if (self._task && self._connected) {
      self._task.send({ data: buildPingReq() });
    }
  }, 50000);
};

MqttClient.prototype._stopPing = function () {
  if (this._pingTimer) { clearInterval(this._pingTimer); this._pingTimer = null; }
};

MqttClient.prototype._scheduleReconnect = function () {
  var self = this;
  self._clearReconnect();
  self._reconnectTimer = setTimeout(function () {
    console.log('[MQTT] 重新连接...');
    self._pathIdx = 0;  // 重置路径索引
    self._tryNextPath();
  }, 5000);
};

MqttClient.prototype._clearReconnect = function () {
  if (this._reconnectTimer) { clearTimeout(this._reconnectTimer); this._reconnectTimer = null; }
  if (this._connTimeout) { clearTimeout(this._connTimeout); this._connTimeout = null; }
};

MqttClient.prototype.close = function () {
  this._stopPing();
  this._clearReconnect();
  this._connected = false;
  if (this._task) { try { this._task.close(); } catch (e) {} this._task = null; }
};

MqttClient.prototype.isConnected = function () {
  return this._connected;
};

module.exports = MqttClient;
