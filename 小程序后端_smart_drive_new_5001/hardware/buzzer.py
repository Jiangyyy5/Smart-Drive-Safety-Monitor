#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""有源蜂鸣器控制 — 增强版：支持多种报警模式。
  - fast:  微睡疲劳 → 急促高频报警 (50ms ON / 50ms OFF, 100% 音量)
  - slow:  分心/打电话 → 缓慢低频报警 (250ms ON / 250ms OFF, 50% PWM 音量)
  - medium: 儿童滞留 → 间歇报警 (100ms ON / 200ms OFF / 100ms ON, 100% 音量)
  - off:   关闭报警
"""

import time
import threading
import RPi.GPIO as GPIO


class Buzzer:
    """有源蜂鸣器：多模式报警。

    active_high=True  -> 发声电平=HIGH, 静音电平=LOW
    active_high=False -> 发声电平=LOW,  静音电平=HIGH
    """

    def __init__(self, pin, active_high=True):
        self.pin = pin
        self.on_level = GPIO.HIGH if active_high else GPIO.LOW
        self.off_level = GPIO.LOW if active_high else GPIO.HIGH
        try:
            GPIO.setup(self.pin, GPIO.OUT)
            GPIO.output(self.pin, self.off_level)
        except Exception as e:
            print("[蜂鸣器] 引脚 %d 初始化异常: %s" % (self.pin, e))
        self._alarming = False
        self._mode = 'off'
        self._thread = None
        # 尝试初始化 PWM（用于 slow 模式低音量）
        self._pwm = None
        try:
            self._pwm = GPIO.PWM(self.pin, 2000)
            self._pwm.start(0)
        except Exception:
            pass

    def _silence(self):
        """强制静音。"""
        try:
            if self._pwm:
                self._pwm.ChangeDutyCycle(0)
            GPIO.output(self.pin, self.off_level)
        except Exception:
            pass

    def _alarm_loop(self):
        """报警循环：根据 mode 选择不同的通断模式。"""
        # 模式定义: (ON时间秒, OFF时间秒, 占空比%, 子周期数)
        patterns = {
            'fast':   [(0.05, 0.05)],                           # 高频急促
            'slow':   [(0.25, 0.25)],                           # 低频缓慢
            'medium': [(0.10, 0.20), (0.10, 0.20), (0, 0.50)], # 间歇
        }

        pattern = patterns.get(self._mode, [(0.05, 0.05)])
        idx = 0

        while self._alarming:
            on_time, off_time = pattern[idx % len(pattern)]
            idx += 1

            if on_time > 0:
                if self._mode == 'slow' and self._pwm:
                    # slow 模式：PWM 50% 低音量
                    self._pwm.ChangeDutyCycle(50)
                else:
                    self._pwm.ChangeDutyCycle(0) if self._pwm else None
                    try:
                        GPIO.output(self.pin, self.on_level)
                    except Exception:
                        break
                time.sleep(on_time)

            if not self._alarming:
                break

            if off_time > 0:
                self._silence()
                time.sleep(off_time)

        self._silence()

    def start_alarm(self, mode='fast'):
        """启动报警。mode: 'fast' | 'slow' | 'medium'"""
        if mode == 'off':
            self.stop_alarm()
            return
        if self._alarming and self._mode == mode:
            return
        # 如果已在报警但模式不同，先停再启
        if self._alarming:
            self.stop_alarm()
        self._mode = mode
        self._alarming = True
        self._thread = threading.Thread(target=self._alarm_loop, daemon=True)
        self._thread.start()

    def stop_alarm(self):
        """停止报警。"""
        self._alarming = False
        t = self._thread
        if t is not None and t.is_alive():
            t.join(timeout=0.5)
        self._thread = None
        self._silence()
