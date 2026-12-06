#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DHT11 温湿度持续监测
   接线: VCC→3.3V(17脚)  DATA→GPIO17(11脚)  GND→GND(14脚)
"""

import RPi.GPIO as GPIO
import time

PIN = 17

GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)

print("=" * 40)
print("  DHT11 温湿度持续监测  GPIO%d" % PIN)
print("  Ctrl+C 停止")
print("=" * 40)


def read():
    GPIO.setup(PIN, GPIO.OUT)
    GPIO.output(PIN, GPIO.LOW)
    time.sleep(0.018)
    GPIO.setup(PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    for _ in range(5000):
        if not GPIO.input(PIN):
            break
    else:
        return None
    for _ in range(5000):
        if GPIO.input(PIN):
            break
    else:
        return None
    for _ in range(5000):
        if not GPIO.input(PIN):
            break
    else:
        return None

    bits = []
    for _ in range(40):
        for _ in range(5000):
            if GPIO.input(PIN):
                break
        ts = time.time()
        for _ in range(5000):
            if not GPIO.input(PIN):
                break
        bits.append(1 if time.time() - ts > 0.000045 else 0)

    if len(bits) < 40:
        return None
    d = [int(''.join(str(b) for b in bits[i*8:(i+1)*8]), 2) for i in range(5)]
    if (d[0] + d[1] + d[2] + d[3]) & 0xFF != d[4]:
        return None
    return (d[2], d[0])


print("  次数  温度  湿度")
print("-" * 25)

count = 0
try:
    while True:
        count += 1
        r = read()
        if r:
            print("  %-4d  %-2dC   %-2d%%" % (count, r[0], r[1]))
        else:
            print("  %-4d  --    --" % count)
        time.sleep(2.0)
except KeyboardInterrupt:
    print("-" * 25)
    print("  停止 (共 %d 次)" % count)
finally:
    GPIO.cleanup()
