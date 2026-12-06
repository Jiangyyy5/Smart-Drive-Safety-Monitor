#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MQTT 云中转客户端 — 将传感器数据和状态发布到 EMQX 云端。
   小程序通过订阅对应 Topic 即可远程接收数据。
   兼容 paho-mqtt 1.x（树莓派系统默认版本）。
"""

import json
import time
import threading

try:
    import paho.mqtt.client as mqtt
    HAS_PAHO = True
except ImportError:
    HAS_PAHO = False
    print("[MQTT] 警告：未安装 paho-mqtt，请执行 sudo apt install python3-paho-mqtt")

# paho-mqtt 2.x 引入了 CallbackAPIVersion，1.x 没有。
# 统一用 VERSION1 回调签名，保证本文件里的回调函数（4 参数）在 2.x 下也正常工作。
try:
    _CALLBACK_API_V1 = mqtt.CallbackAPIVersion.VERSION1
except AttributeError:
    _CALLBACK_API_V1 = None


class MqttClient:
    """EMQX MQTT 发布客户端。"""

    def __init__(self, broker, port, username, password, device_id, state):
        self.broker = broker
        self.port = port
        self.username = username
        self.password = password
        self.device_id = device_id
        self.state = state
        self._connected = False
        self._running = False
        self._client = None
        self._thread = None

    # ---- paho-mqtt 1.x 回调签名 ----
    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self._connected = True
            print("[MQTT] 已连接到 EMQX (%s:%d)" % (self.broker, self.port))
        else:
            self._connected = False
            print("[MQTT] 连接失败，返回码: %d" % rc)

    def _on_disconnect(self, client, userdata, rc):
        self._connected = False
        if rc != 0:
            print("[MQTT] 连接断开 (rc=%d)，将自动重连" % rc)

    def _on_publish(self, client, userdata, mid):
        pass  # 静默

    def start(self):
        """启动 MQTT 客户端并开始定期发布。"""
        if not HAS_PAHO:
            print("[MQTT] paho-mqtt 未安装，MQTT 功能不可用")
            return False

        self._running = True

        # 创建 MQTT 客户端（兼容 paho-mqtt 1.x / 2.x 的回调签名）
        if _CALLBACK_API_V1 is not None:
            self._client = mqtt.Client(
                client_id=self.device_id, clean_session=True,
                callback_api_version=_CALLBACK_API_V1,
            )
        else:
            self._client = mqtt.Client(client_id=self.device_id, clean_session=True)
        self._client.username_pw_set(self.username, self.password)
        self._client.tls_set()  # TLS 加密

        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_publish = self._on_publish

        # 自动重连
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)

        try:
            self._client.connect(self.broker, self.port, keepalive=60)
        except Exception as e:
            print("[MQTT] 连接失败: %s" % e)
            self._client = None
            return False

        # 启动网络循环线程
        self._client.loop_start()

        # 启动发布线程
        self._thread = threading.Thread(target=self._publish_loop, daemon=True)
        self._thread.start()
        print("[MQTT] MQTT 客户端已启动 (device=%s)" % self.device_id)
        return True

    def _publish_loop(self):
        """定时发布传感器数据和状态。"""
        sensors_topic = 'car/%s/sensors' % self.device_id
        status_topic = 'car/%s/status' % self.device_id
        alarm_topic = 'car/%s/alarm' % self.device_id
        last_alarm = None

        while self._running:
            try:
                if not self._connected:
                    time.sleep(1)
                    continue

                snap = self.state.get_snapshot()
                sensor_data = self.state.get_sensor_data()

                # 发布传感器数据
                payload = json.dumps(sensor_data, ensure_ascii=False)
                self._client.publish(sensors_topic, payload, qos=0)

                # 发布系统状态
                status_payload = json.dumps({
                    'system_on': snap['system_on'],
                    'driver_state': snap['driver_state'],
                    'driver_message': snap['driver_message'],
                    'driver_color': snap['driver_color'],
                }, ensure_ascii=False)
                self._client.publish(status_topic, status_payload, qos=0)

                # 报警变化时发布
                current_alarm = snap.get('latest_alarm')
                if current_alarm and current_alarm != last_alarm:
                    alarm_payload = json.dumps({
                        'has_alarm': True,
                        'alarm': current_alarm,
                    }, ensure_ascii=False)
                    self._client.publish(alarm_topic, alarm_payload, qos=1)
                    last_alarm = current_alarm
                elif not current_alarm:
                    last_alarm = None

            except Exception as e:
                print("[MQTT] 发布异常: %s" % e)

            time.sleep(2)

    def stop(self):
        """停止 MQTT 客户端。"""
        self._running = False
        time.sleep(0.3)  # 等发布循环退出
        if self._client:
            try:
                self._client.loop_stop()
            except Exception:
                pass
            try:
                self._client.disconnect()
            except Exception:
                pass
            self._client = None
            print("[MQTT] 已断开连接")
