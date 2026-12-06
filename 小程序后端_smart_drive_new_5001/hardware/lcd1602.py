#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""IIC LCD1602 驱动（PCF8574），从 final.py 抽离。"""

import time
import smbus
from config import LCD_ADDR


class LCD1602:
    """IIC 1602 液晶屏驱动：4 位模式，PCF8574 背光控制。"""

    def __init__(self, addr=LCD_ADDR, bl=1, bus_id=1):
        self.addr = addr
        self.blen = bl
        self.bus = smbus.SMBus(bus_id)
        self._init_lcd()

    def _write_word(self, data):
        temp = data
        if self.blen == 1:
            temp |= 0x08
        else:
            temp &= 0xF7
        self.bus.write_byte(self.addr, temp)

    def _send_command(self, comm):
        # 高4位
        buf = comm & 0xF0
        buf |= 0x04
        self._write_word(buf)
        time.sleep(0.002)
        buf &= 0xFB
        self._write_word(buf)
        # 低4位
        buf = (comm & 0x0F) << 4
        buf |= 0x04
        self._write_word(buf)
        time.sleep(0.002)
        buf &= 0xFB
        self._write_word(buf)

    def _send_data(self, data):
        # 高4位
        buf = data & 0xF0
        buf |= 0x05
        self._write_word(buf)
        time.sleep(0.002)
        buf &= 0xFB
        self._write_word(buf)
        # 低4位
        buf = (data & 0x0F) << 4
        buf |= 0x05
        self._write_word(buf)
        time.sleep(0.002)
        buf &= 0xFB
        self._write_word(buf)

    def _init_lcd(self):
        self._send_command(0x33)
        time.sleep(0.005)
        self._send_command(0x32)
        time.sleep(0.005)
        self._send_command(0x28)
        time.sleep(0.005)
        self._send_command(0x0C)
        time.sleep(0.005)
        self._send_command(0x01)
        time.sleep(0.005)
        self.bus.write_byte(self.addr, 0x08)

    def clear(self):
        self._send_command(0x01)
        time.sleep(0.002)

    def write(self, x, y, text):
        x = max(0, min(15, x))
        y = max(0, min(1, y))
        addr = 0x80 + 0x40 * y + x
        self._send_command(addr)
        for ch in text:
            self._send_data(ord(ch))

    def write_line(self, row, text):
        text = (text + ' ' * 16)[:16]
        self.write(0, row, text)
