#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DHT 温湿度传感器驱动（兼容 DHT11 和 DHT22）。
   使用纯 GPIO 位操作读取，兼容树莓派 5。
"""

import time
import threading

try:
    import RPi.GPIO as GPIO
    HAS_GPIO = True
except ImportError:
    HAS_GPIO = False
    print("[DHT] RPi.GPIO 未安装")


class DHT22:
    """DHT 温湿度传感器（自动兼容 DHT11/DHT22）。"""

    def __init__(self, pin=23):
        self.pin = pin
        self.temperature = 0.0
        self.humidity = 0.0
        self._running = True
        self._lock = threading.Lock()
        self._valid = False

        if HAS_GPIO:
            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)
            print("[DHT] 纯 GPIO 模式，引脚 GPIO%d" % pin)
        else:
            print("[DHT] 无 GPIO，将返回模拟数据")

    def read(self):
        """读取一次，返回 (temperature, humidity)。失败返回 (None, None)。"""
        if not HAS_GPIO:
            return (25.0, 55.0)

        pin = self.pin

        # ---- 以下逻辑与你验证通过的 test_dht22.py 完全一致 ----
        GPIO.setup(pin, GPIO.OUT)
        GPIO.output(pin, GPIO.LOW)
        time.sleep(0.018)          # 18ms 起始信号（DHT11 标准，DHT22 也能响应）
        GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

        # 等待 DHT 拉低
        for _ in range(5000):
            if not GPIO.input(pin):
                break
        else:
            return (None, None)
        # 等待 DHT 拉高
        for _ in range(5000):
            if GPIO.input(pin):
                break
        else:
            return (None, None)
        # 等待数据开始
        for _ in range(5000):
            if not GPIO.input(pin):
                break
        else:
            return (None, None)

        # 读 40 位
        bits = []
        for _ in range(40):
            for _ in range(5000):
                if GPIO.input(pin):
                    break
            ts = time.time()
            for _ in range(5000):
                if not GPIO.input(pin):
                    break
            bits.append(1 if time.time() - ts > 0.000045 else 0)

        if len(bits) < 40:
            return (None, None)

        d = [int(''.join(str(b) for b in bits[i*8:(i+1)*8]), 2) for i in range(5)]

        # 校验
        if (d[0] + d[1] + d[2] + d[3]) & 0xFF != d[4]:
            return (None, None)

        # 自动判断 DHT11 还是 DHT22（DHT11 的 byte1 和 byte3 永远为 0）
        if d[1] == 0 and d[3] == 0:
            # DHT11 格式
            temp = float(d[2])
            hum = float(d[0])
        else:
            # DHT22 格式
            hum = d[0] + d[1] * 0.1
            neg = d[2] & 0x80
            temp = ((d[2] & 0x7F) + d[3] * 0.1) * (-1 if neg else 1)

        with self._lock:
            self.temperature = round(temp, 1)
            self.humidity = round(hum, 1)
            self._valid = True

        return (self.temperature, self.humidity)

    def get_latest(self):
        with self._lock:
            if self._valid:
                return (self.temperature, self.humidity)
            return (None, None)

    def start_reading(self, interval=2.0):
        def _loop():
            while self._running:
                self.read()
                time.sleep(interval)
        t = threading.Thread(target=_loop, daemon=True)
        t.start()
        return t

    def stop(self):
        self._running = False
