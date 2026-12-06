#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""驾驶行为监测模块 — 从视频流取帧 → behavior 检测 → 更新状态 + 回写带框帧。

关键改动:不再自己打开摄像头(避免与 VideoStreamer 抢 /dev/video0),
改为从 streamer.get_frame() 取帧,检测后用 streamer.set_annotated() 回写,
这样网页 MJPEG 就能显示检测框。
"""
import time
import threading

from camera.detector import Detector
from config import DISPLAY_MESSAGES


class FatigueMonitor:
    def __init__(self, state, detector=None, streamer=None,
                 rgb_led=None, buzzer=None, lcd=None):
        """
        state:    SystemState 实例
        detector: Detector 实例(YOLO/onnx 检测器)
        streamer: VideoStreamer 实例(唯一的摄像头拥有者)
        """
        self.state = state
        self.detector = detector or Detector()
        self.streamer = streamer
        self.rgb_led = rgb_led
        self.buzzer = buzzer
        self.lcd = lcd
        self._running = False
        self._thread = None

    def start(self):
        if self.detector.model is None:
            print("[行为监测] 检测模型不可用,无法启动")
            return False
        if self.streamer is None:
            print("[行为监测] 未提供 streamer,无法启动")
            return False

        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        print("[行为监测] 已启动(共用视频流,输出检测框)")
        return True

    def _monitor_loop(self):
        while self._running:
            frame = self.streamer.get_frame()
            if frame is None:
                time.sleep(0.05)
                continue

            # 系统关闭:不检测
            if not self.state.system_on:
                self._update_hardware('off')
                time.sleep(0.2)
                continue

            # behavior 检测(会在 frame 上画框)
            state_key, annotated = self.detector.detect(frame)
            if state_key is None:
                state_key = 'neutral'   # 未检测到危险行为 = 正常驾驶(behavior 模型无"人脸"概念)

            # 带框帧回写给视频流
            self.streamer.set_annotated(annotated)

            # 更新状态
            changed = self.state.set_driver_state(state_key)
            if changed:
                self._update_hardware(state_key)

            time.sleep(0.02)

    def _update_hardware(self, state_key):
        snap = self.state.get_snapshot()

        if self.rgb_led:
            color = snap['driver_color']
            if color and color != 'None':
                self.rgb_led.set_color(int(color.lstrip('#'), 16))
            else:
                self.rgb_led.off()

        if self.buzzer:
            mode = snap['buzzer_mode']
            if mode == 'off':
                self.buzzer.stop_alarm()
            else:
                self.buzzer.start_alarm(mode)

        if self.lcd:
            msg = snap['driver_message'] or DISPLAY_MESSAGES.get(state_key, '')
            self.lcd.write_line(0, msg[:16])

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        if self.buzzer:
            self.buzzer.stop_alarm()
        if self.rgb_led:
            self.rgb_led.off()
