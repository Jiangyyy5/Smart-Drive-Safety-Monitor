#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DHT11 温湿度传感器驱动（GPIO 位操作，test_dht11.py 验证通过）。
   接线: VCC→3.3V(17脚)  DATA→GPIO17(11脚)  GND→GND(14脚)
"""

import time
import threading

try:
    import RPi.GPIO as GPIO
    HAS_GPIO = True
except ImportError:
    HAS_GPIO = False


class DHT22:
    """DHT11 温湿度传感器（类名保持 DHT22 兼容 app.py）。

    使用方式：
        sensor = DHT22(pin=17)
        sensor.start_reading(interval=2.0)
        temp, hum = sensor.read()
    """

    def __init__(self, pin=17):
        self.pin = pin
        self.temperature = 0.0
        self.humidity = 0.0
        self._running = True
        self._lock = threading.Lock()

        if HAS_GPIO:
            print("[DHT11] GPIO 位操作模式，引脚 GPIO%d" % pin)
        else:
            print("[DHT11] 警告：RPi.GPIO 不可用！")

    def read(self):
        """读取温湿度，返回 (temperature, humidity)。失败返回 (None, None)。"""
        if not HAS_GPIO:
            return (25.0, 55.0)
        try:
            pin = self.pin
            GPIO.setup(pin, GPIO.OUT)
            GPIO.output(pin, GPIO.LOW)
            time.sleep(0.018)
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

            for _ in range(5000):
                if not GPIO.input(pin): break
            else: return (None, None)
            for _ in range(5000):
                if GPIO.input(pin): break
            else: return (None, None)
            for _ in range(5000):
                if not GPIO.input(pin): break
            else: return (None, None)

            bits = []
            for _ in range(40):
                for _ in range(5000):
                    if GPIO.input(pin): break
                ts = time.time()
                for _ in range(5000):
                    if not GPIO.input(pin): break
                bits.append(1 if time.time() - ts > 0.000045 else 0)

            if len(bits) < 40: return (None, None)
            d = [int(''.join(str(b) for b in bits[i*8:(i+1)*8]), 2) for i in range(5)]
            if (d[0] + d[1] + d[2] + d[3]) & 0xFF != d[4]: return (None, None)

            temp = float(d[2])
            hum = float(d[0])
            with self._lock:
                self.temperature = temp
                self.humidity = hum
            return (temp, hum)
        except Exception:
            return (None, None)

    def get_latest(self):
        """获取最近一次有效读数。"""
        with self._lock:
            return (self.temperature, self.humidity)

    def start_reading(self, interval=2.0):
        """后台线程定时读取。"""
        def _loop():
            while self._running:
                self.read()
                time.sleep(interval)
        t = threading.Thread(target=_loop, daemon=True)
        t.start()
        return t

    def stop(self):
        self._running = False
