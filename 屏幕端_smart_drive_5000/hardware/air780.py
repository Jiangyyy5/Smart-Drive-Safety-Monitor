#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Air780 通信模块驱动。
   通过 USB 串口 (CDC) 与 Air780 模块通信，使用 AT 指令发送短信。
   在树莓派上识别为 /dev/ttyUSB0（或 /dev/ttyACM0）。
"""

import time
import threading
from config import AIR780_PORT, AIR780_BAUDRATE, SMS_TEMPLATE

try:
    import serial
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False


class Air780:
    """Air780 4G 通信模块：短信发送。

    使用方式：
        modem = Air780(port='/dev/ttyUSB0')
        modem.init()
        modem.send_sms('138xxxx1234', '报警信息内容')
    """

    def __init__(self, port=AIR780_PORT, baudrate=AIR780_BAUDRATE):
        self.port = port
        self.baudrate = baudrate
        self._serial = None
        self._lock = threading.Lock()
        self.initialized = False

        if HAS_SERIAL:
            try:
                self._serial = serial.Serial(port, baudrate, timeout=3.0)
                print("[Air780] 串口 %s 打开成功" % port)
            except Exception as e:
                print("[Air780] 串口打开失败: %s" % e)
        else:
            print("[Air780] pyserial 未安装，短信功能不可用")

    def _send_at(self, cmd, wait_ok=True, timeout=3.0):
        """发送 AT 指令并读取响应。"""
        if self._serial is None:
            print("[Air780] 串口未打开，无法发送: %s" % cmd)
            return ""
        with self._lock:
            try:
                self._serial.write((cmd + '\r\n').encode())
                time.sleep(0.3)
                if wait_ok:
                    response = self._read_until_ok(timeout)
                else:
                    response = self._serial.read(64).decode('utf-8', errors='ignore')
                return response
            except Exception as e:
                print("[Air780] AT 指令异常: %s" % e)
                return ""

    def _read_until_ok(self, timeout=3.0):
        """读取直到收到 OK 或超时。"""
        result = ""
        start = time.time()
        while time.time() - start < timeout:
            if self._serial.in_waiting:
                chunk = self._serial.read(self._serial.in_waiting).decode('utf-8', errors='ignore')
                result += chunk
                if 'OK' in result or 'ERROR' in result:
                    break
            time.sleep(0.1)
        return result

    def init(self):
        """初始化 Air780 模块（AT 握手 + 设置文本模式短信）。"""
        if self._serial is None:
            print("[Air780] 串口不可用，跳过初始化")
            self.initialized = False
            return False

        print("[Air780] 正在初始化...")
        # 测试连接
        resp = self._send_at('AT')
        if 'OK' not in resp:
            print("[Air780] AT 测试失败，请检查模块连接")
            self.initialized = False
            return False

        # 设置文本模式
        self._send_at('AT+CMGF=1')
        # 设置字符集
        self._send_at('AT+CSCS="GSM"')
        # 设置短信中心号码（根据需要修改）
        # self._send_at('AT+CSCA="+861380xxxx500"')

        print("[Air780] 初始化完成")
        self.initialized = True
        return True

    def send_sms(self, phone_number, message):
        """发送短信。"""
        if not self.initialized:
            print("[Air780] 模块未初始化，无法发送短信")
            return False
        if self._serial is None:
            print("[Air780] 串口不可用，模拟发送短信到 %s: %s" % (phone_number, message))
            return False  # 实际部署时改为 True

        # 设置接收号码
        resp = self._send_at('AT+CMGS="%s"' % phone_number, wait_ok=False, timeout=2.0)
        time.sleep(0.2)

        # 发送短信内容 + Ctrl+Z (0x1A) 结束
        with self._lock:
            try:
                self._serial.write((message + '\x1A').encode())
                time.sleep(0.5)
                response = self._serial.read(64).decode('utf-8', errors='ignore')
                if 'OK' in response or 'CMS ERROR' not in response:
                    print("[Air780] 短信已发送到 %s" % phone_number)
                    return True
                else:
                    print("[Air780] 短信发送失败: %s" % response.strip())
                    return False
            except Exception as e:
                print("[Air780] 短信发送异常: %s" % e)
                return False

    def send_stranding_alert(self, phone_number, temp, hum, co2):
        """发送儿童滞留报警短信。"""
        message = SMS_TEMPLATE.format(temp=temp, hum=hum, co2=co2)
        return self.send_sms(phone_number, message)

    def close(self):
        if self._serial:
            self._serial.close()
