# -*- coding: utf-8 -*-
import serial
import time

ser = serial.Serial("/dev/serial0", 9600, timeout=0.2, dsrdtr=False)

buf = b""
last_ok = time.time()

try:
    while True:
        buf += ser.read(10)

        while len(buf) >= 6:
            if buf[0] != 0x2C:
                buf = buf[1:]
                continue

            frame = buf[:6]
            buf = buf[1:]

            if sum(frame[:5]) & 0xFF != frame[5]:
                continue

            co2 = frame[1] * 256 + frame[2]
            print("%d ppm" % co2)
            last_ok = time.time()

        if time.time() - last_ok > 4:
            print("no data")
            last_ok = time.time()

        time.sleep(0.05)

except KeyboardInterrupt:
    ser.close()
    print("\nDone.")
