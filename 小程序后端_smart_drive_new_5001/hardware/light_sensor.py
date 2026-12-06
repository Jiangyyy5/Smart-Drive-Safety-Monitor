#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""光敏传感器驱动：PCF8591 读取光敏数值 + 昼夜判断。"""

import time
import smbus
from config import PCF_ADDR, LIGHT_DAY_THRESHOLD


class LightSensor:
    """光敏传感器：判断白天/黑夜。

    使用方式：
        sensor = LightSensor()
        value = sensor.read()         # 返回光照百分比 (0~100)，值越大光线越强
        is_day = sensor.is_daytime()  # 返回 True=白天, False=黑夜
    """

    def __init__(self, addr=PCF_ADDR, day_threshold=LIGHT_DAY_THRESHOLD):
        self.addr = addr
        self.bus = smbus.SMBus(1)
        self.day_threshold = day_threshold
        self.value = 0

    def read(self):
        """读取光敏传感器，返回光照百分比 (0~100)。值越大光线越强。"""
        try:
            self.bus.write_byte(self.addr, 0x00)
            time.sleep(0.01)
            self.bus.read_byte(self.addr)           # 丢弃第一次读数
            val = self.bus.read_byte(self.addr)     # 实际值
            self.value = (255 - val) / 255 * 100     # 转换为亮度百分比
        except Exception as e:
            print("[光敏] 读取异常: %s" % e)
        return self.value

    def is_daytime(self):
        """判断是否为白天。"""
        self.read()
        return self.value > self.day_threshold

    def get_status(self):
        """返回光照状态字符串。"""
        return 'day' if self.is_daytime() else 'night'

    def get_night_prefix(self):
        """如果是夜晚，返回安全提示前缀，否则返回空字符串。"""
        return "夜晚驾驶，请注意安全：" if not self.is_daytime() else ""
