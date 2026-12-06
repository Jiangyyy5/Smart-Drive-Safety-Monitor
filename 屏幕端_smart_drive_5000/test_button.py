# -*- coding: utf-8 -*-
import RPi.GPIO as GPIO
import time

BTN = {
    1: 4,
    2: 5,
    3: 6,
    4: 12,
    5: 13,
}

GPIO.setmode(GPIO.BCM)
for pin in BTN.values():
    GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

time.sleep(0.1)  # 等上拉稳定

debounce_time = 0.05
last_state = {pin: GPIO.input(pin) for pin in BTN.values()}
last_change = {pin: time.time() for pin in BTN.values()}

print("Press any button (Ctrl+C to stop)")
print("-" * 30)

try:
    while True:
        now = time.time()
        for num, pin in BTN.items():
            state = GPIO.input(pin)
            if state != last_state[pin] and now - last_change[pin] > debounce_time:
                last_state[pin] = state
                last_change[pin] = now
                if state == 0:
                    print(num)
        time.sleep(0.01)

except KeyboardInterrupt:
    GPIO.cleanup()
    print("\nDone.")
