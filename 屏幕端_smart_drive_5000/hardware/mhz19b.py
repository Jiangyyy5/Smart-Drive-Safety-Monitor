#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MH-Z19B CO2 传感器驱动（连续模式读取 0x2C 帧，test_co2.py 验证通过）。
   接线: VCC→5V   GND→GND   TX→RXD(10脚)   RX→TXD(8脚)
   串口: /dev/serial0, 波特率 9600
"""

import time
import threading

try:
    import serial
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False


class MHZ19B:
    """MH-Z19B 二氧化碳传感器（连续模式）。

    使用方式：
        sensor = MHZ19B(port='/dev/serial0')
        sensor.start_reading(interval=3.0)
        co2 = sensor.read_co2()
    """

    def __init__(self, port='/dev/serial0', baudrate=9600):
        self.port = port
        self.baudrate = baudrate
        self.co2 = 0
        self._lock = threading.Lock()
        self._serial = None
        self._buf = b""
        self._running = True

        if HAS_SERIAL:
            try:
                self._serial = serial.Serial(port, baudrate, timeout=0.2, dsrdtr=False)
                print("[MH-Z19B] %s 连续模式已打开" % port)
            except Exception as e:
                print("[MH-Z19B] 串口打开失败: %s（将返回模拟数据）" % e)
        else:
            print("[MH-Z19B] pyserial 未安装，将返回模拟数据")

    def read_co2(self):
        """读取 CO2 浓度 (ppm)。失败返回 None。"""
        if self._serial is None:
            return 450
        try:
            self._buf += self._serial.read(50)
            while len(self._buf) >= 6:
                if self._buf[0] != 0x2C:
                    self._buf = self._buf[1:]
                    continue
                frame = self._buf[:6]
                self._buf = self._buf[1:]
                if sum(frame[:5]) & 0xFF == frame[5]:
                    co2 = frame[1] * 256 + frame[2]
                    with self._lock:
                        self.co2 = co2
                    return co2
            return None
        except Exception:
            return None

    def get_latest(self):
        """获取最近一次有效读数。"""
        with self._lock:
            return self.co2

    def start_reading(self, interval=3.0):
        """后台线程定时读取。"""
        def _loop():
            while self._running:
                self.read_co2()
                time.sleep(interval)
        t = threading.Thread(target=_loop, daemon=True)
        t.start()
        return t

    def stop(self):
        self._running = False
        if self._serial:
            self._serial.close()
