#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RGB-LED PWM 控制，从 final.py 抽离。"""

import RPi.GPIO as GPIO


class RGBLed:
    """通过 PWM 软件调色，支持任意 0xRRGGBB 颜色。"""

    def __init__(self, r_pin, g_pin, b_pin):
        self.r_pin, self.g_pin, self.b_pin = r_pin, g_pin, b_pin
        for pin in (r_pin, g_pin, b_pin):
            try:
                GPIO.setup(pin, GPIO.OUT)
                GPIO.output(pin, GPIO.LOW)
            except Exception as e:
                print("[RGB] 引脚 %d 初始化异常: %s" % (pin, e))
        self.p_r = GPIO.PWM(r_pin, 2000)
        self.p_g = GPIO.PWM(g_pin, 1999)
        self.p_b = GPIO.PWM(b_pin, 5000)
        self.p_r.start(0)
        self.p_g.start(0)
        self.p_b.start(0)

    @staticmethod
    def _map(x, in_min, in_max, out_min, out_max):
        return (x - in_min) * (out_max - out_min) / (in_max - in_min) + out_min

    def set_color(self, col):
        """设置 RGB-LED 颜色 (0xRRGGBB 格式)。"""
        r = (col & 0xFF0000) >> 16
        g = (col & 0x00FF00) >> 8
        b = (col & 0x0000FF)
        self.p_r.ChangeDutyCycle(self._map(r, 0, 255, 0, 100))
        self.p_g.ChangeDutyCycle(self._map(g, 0, 255, 0, 100))
        self.p_b.ChangeDutyCycle(self._map(b, 0, 255, 0, 100))

    def off(self):
        """关闭 RGB-LED。"""
        self.p_r.ChangeDutyCycle(0)
        self.p_g.ChangeDutyCycle(0)
        self.p_b.ChangeDutyCycle(0)

    def stop(self):
        """停止所有 PWM 输出。"""
        self.p_r.stop()
        self.p_g.stop()
        self.p_b.stop()
