#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PCF8591 8 位 A/D、D/A 转换器驱动，从 final.py 抽离。"""

import smbus
from config import PCF_ADDR


class PCF8591:
    """8 位 A/D、D/A 转换器，用于光敏传感器的模数转换。"""

    def __init__(self, addr=PCF_ADDR, bus_id=1):
        self.addr = addr
        self.bus = smbus.SMBus(bus_id)

    def read(self, chn):
        """读取指定模拟通道 chn(0~3) 的 ADC 转换值，返回 0~255。"""
        try:
            if chn == 0:
                self.bus.write_byte(self.addr, 0x40)
            elif chn == 1:
                self.bus.write_byte(self.addr, 0x41)
            elif chn == 2:
                self.bus.write_byte(self.addr, 0x42)
            elif chn == 3:
                self.bus.write_byte(self.addr, 0x43)
            self.bus.read_byte(self.addr)
        except Exception as e:
            print("[PCF8591] 地址 0x%02X 读取异常: %s" % (self.addr, e))
        return self.bus.read_byte(self.addr)

    def write(self, val):
        """D/A 输出。"""
        try:
            self.bus.write_byte_data(self.addr, 0x40, int(val))
        except Exception as e:
            print("[PCF8591] 地址 0x%02X 写入异常: %s" % (self.addr, e))
