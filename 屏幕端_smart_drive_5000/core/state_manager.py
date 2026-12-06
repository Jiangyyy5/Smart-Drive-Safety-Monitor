#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""系统状态管理器 — 所有模块间的共享状态中心。

使用 threading.RLock 保证线程安全。
检测线程写入状态，Flask 读取状态，WebSocket 推送变更。
"""

import threading
import time
from config import STATE_TABLE, DISPLAY_MESSAGES, NIGHT_PREFIX


class SystemState:
    """全局共享状态对象。所有模块通过此对象交换数据。"""

    def __init__(self):
        self._lock = threading.RLock()

        # ---- 系统开关 ----
        self.system_on = False

        # ---- 驾驶员状态 ----
        self.driver_state = 'off'        # off/noface/neutral/distraction/cellphone/microsleep
        self.driver_message = ''         # 显示文字
        self.driver_color = None         # RGB 颜色
        self.buzzer_mode = 'off'         # fast/slow/medium/off

        # ---- 驾驶评分 ----
        self.driving_score = 100         # 0-100
        self.grade = 'A'                 # A/B/C/D
        self.score_level = 'green'       # green/yellow/orange/red
        self.score_factors = {}          # {fatigue,distraction,behavior,seatbelt,emotion}

        # ---- 界面(物理按钮切换) ----
        self.current_view = 'dashboard'  # dashboard/score/temp/humidity/co2/light

        # ---- 光照 ----
        self.light_value = 0             # ADC 值 0~255
        self.is_night = False            # 是否夜晚

        # ---- 环境传感器 ----
        self.temperature = 0.0
        self.humidity = 0.0
        self.co2 = 0

        # ---- 儿童滞留 ----
        self.child_detected = False
        self.stranding_alarm = False     # 是否触发儿童滞留报警

        # ---- 报警记录 ----
        self.latest_alarm = None         # 最新报警信息: {type, message, timestamp}

        # ---- 时间戳 ----
        self.last_state_change = time.time()
        self.last_sensor_update = time.time()

    # ========== 系统开关 ==========
    def toggle_power(self):
        """切换系统开关。返回新的开关状态。"""
        with self._lock:
            self.system_on = not self.system_on
            if not self.system_on:
                self.driver_state = 'off'
                self.driver_message = ''
                self.driver_color = None
                self.buzzer_mode = 'off'
            else:
                self.driver_state = 'noface'
                self.driver_message = DISPLAY_MESSAGES['noface']
                self.driver_color = STATE_TABLE['noface'][1]
                self.buzzer_mode = 'off'
            self.last_state_change = time.time()
            return self.system_on

    # ========== 驾驶员状态 ==========
    def set_driver_state(self, state_key):
        """设置驾驶员状态。不重复设置相同状态。

        state_key: 'off'|'noface'|'neutral'|'distraction'|'cellphone'|'microsleep'
        """
        with self._lock:
            if state_key == self.driver_state:
                return False  # 状态未变化

            self.driver_state = state_key
            info = STATE_TABLE.get(state_key, STATE_TABLE['noface'])
            self.driver_color = info[1]
            self.buzzer_mode = info[2]

            # 生成显示消息
            base_msg = DISPLAY_MESSAGES.get(state_key, '')
            if self.is_night and state_key not in ('off',):
                self.driver_message = NIGHT_PREFIX + base_msg
            else:
                self.driver_message = base_msg

            self.last_state_change = time.time()
            return True

    # ========== 光照 ==========
    def set_light(self, adc_value):
        """更新光敏传感器数据并判断昼夜。"""
        with self._lock:
            self.light_value = adc_value
            old_night = self.is_night
            self.is_night = adc_value <= 100  # 低于阈值=黑夜
            # 如果昼夜状态改变，更新显示消息
            if old_night != self.is_night:
                base_msg = DISPLAY_MESSAGES.get(self.driver_state, '')
                if self.is_night and self.driver_state != 'off':
                    self.driver_message = NIGHT_PREFIX + base_msg
                else:
                    self.driver_message = base_msg

    # ========== 环境传感器 ==========
    def set_sensors(self, temp=None, hum=None, co2=None):
        """更新传感器数据。传入 None 表示不更新该项。"""
        with self._lock:
            if temp is not None:
                self.temperature = temp
            if hum is not None:
                self.humidity = hum
            if co2 is not None:
                self.co2 = co2
            self.last_sensor_update = time.time()

    # ========== 驾驶评分 ==========
    def set_driving_score(self, score, grade, level, factors):
        """由评分线程写入驾驶评分。"""
        with self._lock:
            self.driving_score = score
            self.grade = grade
            self.score_level = level
            self.score_factors = factors

    # ========== 界面切换 ==========
    def set_view(self, view):
        """物理按钮切换当前显示界面。"""
        with self._lock:
            self.current_view = view

    # ========== 儿童滞留 ==========
    def set_child_detected(self, detected):
        with self._lock:
            self.child_detected = detected

    def trigger_stranding_alarm(self, temp, hum, co2):
        """触发儿童滞留报警。"""
        with self._lock:
            self.stranding_alarm = True
            self.latest_alarm = {
                'type': 'child_stranding',
                'message': f'检测到儿童滞留！温度：{temp}°C，湿度：{hum}%，CO2：{co2}ppm',
                'temperature': temp,
                'humidity': hum,
                'co2': co2,
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
            }

    def clear_alarm(self):
        """清除报警状态。"""
        with self._lock:
            self.stranding_alarm = False

    # ========== 获取完整状态快照（供 API 使用） ==========
    def get_snapshot(self):
        """返回当前状态的快照字典。线程安全。"""
        with self._lock:
            return {
                'system_on': self.system_on,
                'driver_state': self.driver_state,
                'driver_message': self.driver_message,
                'driver_color': ('#%06X' % self.driver_color) if self.driver_color else None,
                'buzzer_mode': self.buzzer_mode,
                'light_value': self.light_value,
                'is_night': self.is_night,
                'temperature': self.temperature,
                'humidity': self.humidity,
                'co2': self.co2,
                'child_detected': self.child_detected,
                'stranding_alarm': self.stranding_alarm,
                'latest_alarm': self.latest_alarm,
                'driving_score': self.driving_score,
                'grade': self.grade,
                'score_level': self.score_level,
                'score_factors': self.score_factors,
                'current_view': self.current_view,
            }

    def get_sensor_data(self):
        """返回传感器数据快照。"""
        with self._lock:
            return {
                'temperature': self.temperature,
                'humidity': self.humidity,
                'co2': self.co2,
                'light_value': self.light_value,
                'is_night': self.is_night,
                'driving_score': self.driving_score,
                'grade': self.grade,
                'score_level': self.score_level,
                'score_factors': self.score_factors,
            }
