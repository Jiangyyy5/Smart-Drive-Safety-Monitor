#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""疲劳驾驶监测模块 — 整合摄像头检测 + 硬件输出。"""

import time
import threading
import cv2

from camera.detector import Detector
from config import DISPLAY_MESSAGES


class FatigueMonitor:
    """疲劳驾驶监测。

    运行在独立线程中，循环执行：
      摄像头采集 → YOLO检测 → 更新StateManager → 硬件输出
    """

    def __init__(self, state, detector=None, rgb_led=None, buzzer=None, lcd=None):
        """
        state:     SystemState 实例（共享状态）
        detector:  Detector 实例（YOLO检测器）
        rgb_led:   RGBLed 实例
        buzzer:    Buzzer 实例
        lcd:       LCD1602 实例（可选，保留 LCD 兼容）
        """
        self.state = state
        self.detector = detector or Detector()
        self.rgb_led = rgb_led
        self.buzzer = buzzer
        self.lcd = lcd
        self._running = False
        self._thread = None
        self.cap = None

    def start(self):
        """启动监测线程。"""
        if self.detector.model is None:
            print("[疲劳监测] YOLO 模型不可用，无法启动")
            return False

        # 打开摄像头
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            print("[疲劳监测] 无法打开摄像头")
            return False

        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        print("[疲劳监测] 已启动")
        return True

    def _monitor_loop(self):
        """主监测循环。"""
        while self._running:
            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            # 系统关闭时：不检测，仅限硬件输出为 off 状态
            if not self.state.system_on:
                self._update_hardware('off')
                time.sleep(0.2)
                continue

            # 运行 YOLO 检测
            state_key, annotated_frame = self.detector.detect(frame)
            if state_key is None:
                state_key = 'noface'

            # 更新状态管理器
            changed = self.state.set_driver_state(state_key)

            # 更新硬件输出
            if changed:
                self._update_hardware(state_key)

            time.sleep(0.03)  # ~30 FPS

    def _update_hardware(self, state_key):
        """根据状态更新 RGB-LED、蜂鸣器、LCD。"""
        snap = self.state.get_snapshot()

        # RGB-LED
        if self.rgb_led:
            color = snap['driver_color']
            if color and color != 'None':
                # 将 '#RRGGBB' 转为 0xRRGGBB 整数
                hex_color = int(color.lstrip('#'), 16)
                self.rgb_led.set_color(hex_color)
            else:
                self.rgb_led.off()

        # 蜂鸣器
        if self.buzzer:
            mode = snap['buzzer_mode']
            if mode == 'off':
                self.buzzer.stop_alarm()
            else:
                self.buzzer.start_alarm(mode)

        # LCD1602（保留兼容）
        if self.lcd:
            msg = snap['driver_message'] or DISPLAY_MESSAGES.get(state_key, '')
            self.lcd.write_line(0, msg[:16])

    def stop(self):
        """停止监测。"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        if self.cap:
            self.cap.release()
        if self.buzzer:
            self.buzzer.stop_alarm()
        if self.rgb_led:
            self.rgb_led.off()
