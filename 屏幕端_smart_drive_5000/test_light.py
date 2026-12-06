# -*- coding: utf-8 -*-
import smbus
import time

addr = 0x48
bus = smbus.SMBus(1)

try:
    while True:
        bus.write_byte(addr, 0x00)
        time.sleep(0.01)
        bus.read_byte(addr)
        val = bus.read_byte(addr)
        pct = (255 - val) / 255 * 100
        print("%.0f%%" % pct)
        time.sleep(0.5)
except KeyboardInterrupt:
    bus.close()
