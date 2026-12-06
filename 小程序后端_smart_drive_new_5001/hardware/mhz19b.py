#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CO2 传感器驱动（串口被动接收型）。
   传感器通过 /dev/serial0 以 9600 波特率持续发送 6 字节数据帧，
   模块从串口流中解析帧并提取 CO2 浓度值。
   帧格式：0x2C + CO2高字节 + CO2低字节 + 2字节数据 + 校验和
   测量范围：0~5000 ppm。
"""

import time
import threading

try:
    import serial
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False
    print("[CO2] 警告：未安装 pyserial，请执行 pip install pyserial")


class MHZ19B:
    """CO2 二氧化碳传感器（串口被动接收型）。

    使用方式：
        sensor = MHZ19B(port='/dev/serial0')
        co2 = sensor.read_co2()  # 返回 CO2 浓度 (ppm)
    """

    # 帧头标识
    FRAME_HEADER = 0x2C
    FRAME_LENGTH = 6

    def __init__(self, port='/dev/serial0', baudrate=9600):
        self.port = port
        self.baudrate = baudrate
        self.co2 = 0
        self._lock = threading.Lock()
        self._serial = None
        self._running = True
        self._buf = b""
        self._last_ok = time.time()

        if HAS_SERIAL:
            try:
                self._serial = serial.Serial(
                    port=port,
                    baudrate=baudrate,
                    timeout=0.2,
                    dsrdtr=False
                )
                print("[CO2] 串口 %s 打开成功" % port)
            except Exception as e:
                print("[CO2] 串口打开失败: %s（将返回模拟数据）" % e)
        else:
            print("[CO2] pyserial 未安装，将返回模拟数据")

    def _parse_frame(self):
        """从串口缓冲区解析一帧数据。返回 CO2 值或 None。"""
        if self._serial is None:
            return None

        try:
            # 读取最多 10 字节追加到缓冲区
            chunk = self._serial.read(10)
            if chunk:
                self._buf += chunk

            while len(self._buf) >= self.FRAME_LENGTH:
                # 查找帧头
                if self._buf[0] != self.FRAME_HEADER:
                    self._buf = self._buf[1:]
                    continue

                frame = self._buf[:self.FRAME_LENGTH]
                self._buf = self._buf[1:]

                # 校验和：前5字节之和的低8位应等于第6字节
                if (sum(frame[:5]) & 0xFF) != frame[5]:
                    continue

                co2 = frame[1] * 256 + frame[2]
                self._last_ok = time.time()
                return co2

        except Exception as e:
            print("[CO2] 通信异常: %s" % e)

        # 超时检测
        if time.time() - self._last_ok > 4:
            # 超过4秒无有效数据，但不打印（由调用方处理）
            self._last_ok = time.time()

        return None

    def read_co2(self):
        """读取 CO2 浓度 (ppm)。失败返回 None。"""
        if self._serial is None:
            # 开发环境模拟数据
            with self._lock:
                self.co2 = 450
            return 450

        co2 = self._parse_frame()
        if co2 is not None:
            with self._lock:
                self.co2 = co2
            return co2
        return None

    def get_latest(self):
        """获取最近一次有效读数。"""
        with self._lock:
            return self.co2

    def start_reading(self, interval=0.05):
        """后台线程持续从串口解析帧数据。"""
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
