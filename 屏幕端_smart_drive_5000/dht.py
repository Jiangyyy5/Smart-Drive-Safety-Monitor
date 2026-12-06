#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DHT11 传感器驱动 (基于 pigpio 硬件 tick)
   pigpio 使用树莓派本地 DMA 计时，不受网络延迟影响
   触发时需连接 pigpiod 守护进程
"""

import time
import pigpio

DHT_GOOD = 0
DHT_BAD_CHECKSUM = 1
DHT_BAD_DATA = 2
DHT_TIMEOUT = 3


class DHT11:
    """DHT11 温湿度传感器 (pigpio 版本)"""

    def __init__(self, pi, gpio, callback=None):
        self._pi = pi
        self._gpio = gpio
        self._callback = callback

        self._new_data = False
        self._in_code = False
        self._bits = 0
        self._code = 0

        self._status = DHT_TIMEOUT
        self._temperature = 0.0
        self._humidity = 0.0

        pi.set_mode(gpio, pigpio.INPUT)
        self._last_edge_tick = pi.get_current_tick() - 10000
        # 上升沿触发 —— 硬件 tick 计时，不受网络延迟影响
        self._cb_id = pi.callback(gpio, pigpio.RISING_EDGE, self._rising_edge)

    def _datum(self):
        return {
            'gpio': self._gpio,
            'status': self._status,
            'temperature': self._temperature,
            'humidity': self._humidity,
        }

    def _validate_DHT11(self, b1, b2, b3, b4):
        t = b2
        h = b4
        if ((t >= 0) and (t <= 50)) or ((h >= 20) and (h <= 90)):
            valid = True
        else:
            valid = False
        return (valid, t + b1 / 100, h + b3 / 100)

    def _decode_dht11(self):
        """
              +-------+
              | DHT11 |
              +-------+
        Temp C  0-50
        RH%     20-80

                 0      1      2      3      4
              +------+------+------+------+------+
              |chksum| temp | 0x00 |  RH  | 0x00 |
              +------+------+------+------+------+
        """
        b0 = self._code & 0xff          # checksum
        b1 = (self._code >> 8) & 0xff   # temp integer
        b2 = (self._code >> 16) & 0xff  # temp decimal (always 0)
        b3 = (self._code >> 24) & 0xff  # humidity integer
        b4 = (self._code >> 32) & 0xff  # humidity decimal (always 0)

        chksum = (b1 + b2 + b3 + b4) & 0xFF

        if chksum == b0:
            valid, t, h = self._validate_DHT11(b1, b2, b3, b4)
            if valid:
                self._temperature = t
                self._humidity = h
                self._status = DHT_GOOD
            else:
                self._status = DHT_BAD_DATA
        else:
            self._status = DHT_BAD_CHECKSUM
        self._new_data = True

    def _rising_edge(self, gpio, level, tick):
        """上升沿回调 — 使用树莓派本地硬件 tick"""
        edge_len = pigpio.tickDiff(self._last_edge_tick, tick)
        self._last_edge_tick = tick

        if edge_len > 10000:            # 长间隔 = 帧开始
            self._in_code = True
            self._bits = -2
            self._code = 0
        elif self._in_code:
            self._bits += 1
            if self._bits >= 1:
                self._code <<= 1
                if 60 <= edge_len <= 150:
                    if edge_len > 100:   # 1 bit
                        self._code += 1
                    # else: 0 bit (不操作)
                else:
                    self._in_code = False
            if self._in_code and self._bits == 40:
                self._decode_dht11()
                self._in_code = False

    def _trigger(self, ajust=0):
        """发送起始信号。
           ajust: 远程连接时补偿网络延迟(ms)，可为负数
           实测: SSH/VNC 远程时 ajust 约 10-15ms
        """
        self._new_data = False
        self._status = DHT_TIMEOUT
        self._pi.write(self._gpio, 0)
        time.sleep((18 + ajust) / 1000.0)
        self._pi.set_mode(self._gpio, pigpio.INPUT)

    def cancel(self):
        if self._cb_id is not None:
            self._cb_id.cancel()
            self._cb_id = None

    def read(self, ajust=0):
        """读取一次，返回字典 {status, temperature, humidity}"""
        self._trigger(ajust)
        for i in range(5):          # 最多等 0.25 秒
            time.sleep(0.05)
            if self._new_data:
                break
        datum = self._datum()
        if self._callback is not None:
            self._callback(datum)
        return datum
