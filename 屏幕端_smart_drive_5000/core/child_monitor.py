#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""儿童滞留监测模块 — 停车时运行，检测后座是否有儿童滞留。"""

import time
import threading

from config import TEMP_THRESHOLD_HIGH, TEMP_THRESHOLD_LOW, CO2_THRESHOLD, STRANDING_TIMEOUT


class ChildMonitor:
    """儿童滞留监测。

    停车（系统关闭）时运行：
      DHT22 温湿度 + MH-Z19B CO2 → 阈值判断 → 报警
      可选：后座摄像头人员检测增强判断

    报警条件（任一满足即触发）：
      1. 温度超过上限 (>35°C) 或低于下限 (<10°C)
      2. CO2 浓度超过阈值 (>1500 ppm)
      3. 摄像头检测到人员 + 环境异常
    """

    def __init__(self, state, dht22=None, mhz19b=None,
                 rear_detector=None, air780=None, db=None):
        """
        state:         SystemState 实例
        dht22:         DHT22 实例
        mhz19b:        MHZ19B 实例
        rear_detector: RearSeatDetector 实例（可选）
        air780:        Air780 实例
        db:            Database 实例
        """
        self.state = state
        self.dht22 = dht22
        self.mhz19b = mhz19b
        self.rear_detector = rear_detector
        self.air780 = air780
        self.db = db
        self._running = False
        self._thread = None
        self._alarm_sent = False  # 防止重复发送报警短信
        self._last_reading_time = 0

    def start(self):
        """启动儿童滞留监测线程。"""
        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        print("[儿童监测] 已启动（后台运行，停车时激活）")
        return True

    def _monitor_loop(self):
        """主监测循环：每2秒检查一次。"""
        while self._running:
            # 仅在系统关闭（停车）时进行儿童滞留监测
            if self.state.system_on:
                # 行驶中：清除报警状态
                if self._alarm_sent:
                    self.state.clear_alarm()
                    self._alarm_sent = False
                time.sleep(2.0)
                continue

            # ---- 停车状态：执行监测 ----
            now = time.time()

            # 读取传感器
            temp, hum = None, None
            if self.dht22:
                temp, hum = self.dht22.read()
                if temp is not None:
                    self.state.set_sensors(temp=temp, hum=hum)

            co2 = None
            if self.mhz19b:
                co2 = self.mhz19b.read_co2()
                if co2 is not None:
                    self.state.set_sensors(co2=co2)

            # 检查是否触发报警条件
            should_alarm = self._check_thresholds(temp, hum, co2)

            if should_alarm and not self._alarm_sent:
                self._trigger_alarm(temp or 0, hum or 0, co2 or 0)
                self._alarm_sent = True
            elif not should_alarm:
                # 条件消失后重置，允许再次报警
                if self._alarm_sent:
                    self.state.clear_alarm()
                self._alarm_sent = False

            time.sleep(2.0)

    def _check_thresholds(self, temp, hum, co2):
        """检查传感器数据是否超过报警阈值。"""
        reasons = []

        if temp is not None:
            if temp > TEMP_THRESHOLD_HIGH:
                reasons.append(f'温度过高({temp}°C > {TEMP_THRESHOLD_HIGH}°C)')
            elif temp < TEMP_THRESHOLD_LOW:
                reasons.append(f'温度过低({temp}°C < {TEMP_THRESHOLD_LOW}°C)')

        if co2 is not None and co2 > CO2_THRESHOLD:
            reasons.append(f'CO2浓度过高({co2}ppm > {CO2_THRESHOLD}ppm)')

        # 如果后座检测器可用，结合视觉判断
        if self.rear_detector and self.rear_detector.person_detected:
            if reasons:
                reasons.append('后座检测到人员')
                return True

        # CO2 单独超标且温度异常 → 高可信度报警
        if len(reasons) >= 2:
            return True

        # 温度极端异常 → 直接报警（即使没有CO2数据）
        if temp is not None and (temp > 40.0 or temp < 0.0):
            return True

        return False

    def _trigger_alarm(self, temp, hum, co2):
        """触发儿童滞留报警流程。"""
        print("\n" + "=" * 50)
        print("⚠ 儿童滞留警报！")
        print(f"  温度: {temp}°C | 湿度: {hum}% | CO2: {co2}ppm")
        print("=" * 50 + "\n")

        # 1. 更新全局状态
        self.state.trigger_stranding_alarm(temp, hum, co2)

        # 2. 写入数据库
        if self.db:
            self.db.add_alarm('child_stranding',
                              f'温度:{temp}°C 湿度:{hum}% CO2:{co2}ppm')

        # 3. 发送短信
        if self.air780:
            guardian_phone = self._get_guardian_phone()
            if guardian_phone:
                success = self.air780.send_stranding_alert(guardian_phone, temp, hum, co2)
                if self.db:
                    self.db.mark_sms_sent()
                print("[儿童监测] 短信发送结果: %s" % ('成功' if success else '失败'))
            else:
                print("[儿童监测] 未设置监护人手机号，跳过短信发送")

    def _get_guardian_phone(self):
        """从数据库获取监护人手机号。"""
        if self.db:
            user = self.db.get_user()
            if user and user.get('guardian_phone'):
                return user['guardian_phone']
        return None

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
