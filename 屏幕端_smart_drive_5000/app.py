#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
#  智能驾驶安全监测系统 — Flask 主应用
#  传感器全部使用 test_*.py 验证通过的代码,不依赖 hardware/ 驱动层
#  启动方式: python3 app.py   然后浏览器访问 http://[树莓派IP]:5000
# =============================================================================

import os, sys, time, threading
from flask import Flask, render_template, send_from_directory

# ---- 配置 ----
from config import (
    FLASK_HOST, FLASK_PORT, SECRET_KEY,
    PIN_POWER, PCF_ADDR,
)

# ---- 硬件驱动 ----
from hardware.air780 import Air780

# ---- 传感器原始库(直接用 test_*.py 的方式) ----
try:
    import RPi.GPIO as GPIO
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    HAS_GPIO = True
except ImportError:
    HAS_GPIO = False

try:
    import smbus
    HAS_SMBUS = True
except ImportError:
    HAS_SMBUS = False

try:
    import serial as _serial
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False

# ---- 摄像头 ----
from camera.detector import Detector
from camera.streamer import VideoStreamer

# ---- 核心逻辑 ----
from core.state_manager import SystemState
from core.fatigue_monitor import FatigueMonitor
from core.child_monitor import ChildMonitor
from core.database import Database

# ---- API ----
from api.routes import api_bp, init_api
from api.websocket import init_websocket, start_push_thread


# ===================================================================
#  传感器读取函数(直接复制 test_*.py 验证通过的代码)
# ===================================================================

DHT_PIN = 17               # test_dht11.py: GPIO17
CO2_PORT = "/dev/serial0"  # test_co2.py: /dev/serial0
LIGHT_ADDR = PCF_ADDR      # test_light.py: 0x48

_dht11_lock = threading.Lock()   # DHT11 不能并发读


def _read_dht11():
    """DHT11 温湿度 —— test_dht11.py GPIO 位操作,验证通过。"""
    if not HAS_GPIO:
        return None
    with _dht11_lock:
        try:
            pin = DHT_PIN
            GPIO.setup(pin, GPIO.OUT)
            GPIO.output(pin, GPIO.LOW)
            time.sleep(0.018)
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

            for _ in range(5000):
                if not GPIO.input(pin): break
            else: return None
            for _ in range(5000):
                if GPIO.input(pin): break
            else: return None
            for _ in range(5000):
                if not GPIO.input(pin): break
            else: return None

            bits = []
            for _ in range(40):
                for _ in range(5000):
                    if GPIO.input(pin): break
                ts = time.time()
                for _ in range(5000):
                    if not GPIO.input(pin): break
                bits.append(1 if time.time() - ts > 0.000045 else 0)

            if len(bits) < 40: return None
            d = [int(''.join(str(b) for b in bits[i*8:(i+1)*8]), 2) for i in range(5)]
            if (d[0] + d[1] + d[2] + d[3]) & 0xFF != d[4]: return None
            return (float(d[2]), float(d[0]))  # (temp, hum)
        except Exception:
            return None


# CO2 连续模式全局状态
_co2_ser = None
_co2_buf = b""


def _read_co2():
    """CO2 浓度 —— test_co2.py /dev/serial0 连续模式 0x2C 帧,验证通过。"""
    global _co2_ser, _co2_buf
    if not HAS_SERIAL:
        return None
    try:
        if _co2_ser is None:
            _co2_ser = _serial.Serial(CO2_PORT, 9600, timeout=0.2, dsrdtr=False)
        _co2_buf += _co2_ser.read(50)
        while len(_co2_buf) >= 6:
            if _co2_buf[0] != 0x2C:
                _co2_buf = _co2_buf[1:]
                continue
            frame = _co2_buf[:6]
            _co2_buf = _co2_buf[1:]
            if sum(frame[:5]) & 0xFF == frame[5]:
                return frame[1] * 256 + frame[2]
        return None
    except Exception:
        return None


# 光敏全局状态
_light_bus = None


def _read_light():
    """光敏 ADC —— test_light.py PCF8591 0x48,验证通过。"""
    global _light_bus
    if not HAS_SMBUS:
        return 0
    try:
        if _light_bus is None:
            _light_bus = smbus.SMBus(1)
        _light_bus.write_byte(LIGHT_ADDR, 0x00)
        time.sleep(0.01)
        _light_bus.read_byte(LIGHT_ADDR)         # 空读
        return _light_bus.read_byte(LIGHT_ADDR)  # 实际值
    except Exception:
        return 0


# ===================================================================
#  传感器包装类(兼容 child_monitor 的 dht22.read() / mhz19b.read_co2())
# ===================================================================

class DHT11Sensor:
    """DHT11 包装,提供与 hardware/dht22.py 相同的 read()/get_latest() 接口。"""
    def __init__(self):
        self.temperature = 0.0
        self.humidity = 0.0

    def read(self):
        r = _read_dht11()
        if r:
            self.temperature, self.humidity = r
            return r
        return (None, None)

    def get_latest(self):
        return (self.temperature, self.humidity)


class CO2Sensor:
    """CO2 包装,提供与 hardware/mhz19b.py 相同的 read_co2()/get_latest() 接口。"""
    def __init__(self):
        self.co2 = 0

    def read_co2(self):
        r = _read_co2()
        if r is not None and r > 0:
            self.co2 = r
        return r

    def get_latest(self):
        return self.co2


# ===================================================================
#  Flask 应用工厂
# ===================================================================

def create_app():
    app = Flask(__name__,
                template_folder='web/templates',
                static_folder='web/static')
    app.config['SECRET_KEY'] = SECRET_KEY
    app.register_blueprint(api_bp, url_prefix='/api')

    @app.route('/')
    def index():
        return render_template('index.html')

    # 手动测试语音:浏览器/curl 访问 /api/test_speak 应能听到一句话
    @app.route('/api/test_speak')
    def _test_speak():
        try:
            from test_speaker import say
            threading.Thread(
                target=lambda: say("这是一条测试语音，扬声器工作正常"),
                daemon=True).start()
            return {"ok": True, "msg": "已触发测试语音"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    eye_path = '/home/pi/eye_animation'
    if os.path.exists(eye_path):
        @app.route('/eye_animation/<path:filename>')
        def eye_animation(filename):
            return send_from_directory(eye_path, filename)

    return app


# ===================================================================
#  硬件初始化(仅保留 LCD / RGB / Buzzer / Air780)
# ===================================================================

def init_hardware():
    hw = {}
    hw['gpio_available'] = HAS_GPIO

    # ---- 温湿度:DHT11(test_dht11.py 验证通过) ----
    hw['dht22'] = DHT11Sensor()
    print("[初始化] DHT11 温湿度就绪(GPIO%d 位操作,来自 test_dht11.py)" % DHT_PIN)

    # ---- CO2:MH-Z19B(test_co2.py 验证通过) ----
    hw['mhz19b'] = CO2Sensor()
    print("[初始化] CO2 传感器就绪(%s 连续模式,来自 test_co2.py)" % CO2_PORT)

    # ---- 光敏:PCF8591(test_light.py 验证通过) ----
    hw['light_sensor'] = True  # 占位标记,实际读取用 _read_light()
    print("[初始化] 光敏传感器就绪(PCF8591 0x%02X,来自 test_light.py)" % LIGHT_ADDR)

    # ---- Air780 短信模块 ----
    try:
        hw['air780'] = Air780()
        hw['air780'].init()
        print("[初始化] Air780 短信模块就绪")
    except Exception as e:
        print("[初始化] Air780 失败: %s" % e)
        hw['air780'] = None

    return hw


# ===================================================================
#  触摸开关
# ===================================================================

def setup_touch_switch(hw, state):
    if not HAS_GPIO:
        print("[开关] GPIO 不可用,跳过触摸开关")
        return
    try:
        GPIO.setup(PIN_POWER, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    except Exception as e:
        print("[开关] 引脚配置失败: %s" % e)
        return

    DEBOUNCE_COUNT = 3
    POLL_INTERVAL = 0.02
    btn_count = 0
    btn_ready = True

    def _button_loop():
        nonlocal btn_count, btn_ready
        while True:
            try:
                pressed = (GPIO.input(PIN_POWER) == GPIO.LOW)
            except Exception:
                pressed = False
            if pressed:
                if btn_count < DEBOUNCE_COUNT:
                    btn_count += 1
                if btn_count >= DEBOUNCE_COUNT and btn_ready:
                    btn_ready = False
                    new_state = state.toggle_power()
                    print("[开关] 系统已%s" % ('开启' if new_state else '关闭'))
            else:
                btn_count = 0
                btn_ready = True
            time.sleep(POLL_INTERVAL)

    threading.Thread(target=_button_loop, daemon=True).start()
    print("[开关] 触摸开关就绪 (GPIO%d)" % PIN_POWER)


# ===================================================================
#  主入口
# ===================================================================

def main():
    print("=" * 55)
    print("  智能驾驶安全监测系统 v2.0")
    print("  启动中...")
    print("=" * 55)

    # 1. 数据库
    db = Database()
    print("[系统] 数据库就绪")

    # 2. 全局状态
    state = SystemState()
    # 无物理开关时默认开机,保证检测/评分立即运行(有触摸开关仍可再切换)
    if not state.system_on:
        state.toggle_power()
        print("[系统] 已默认开机 (system_on=True)")

    # 3. 硬件
    hw = init_hardware()

    # 4. 摄像头
    streamer = VideoStreamer(camera_id=0)
    streamer.start()

    # 5. YOLO
    detector = Detector()

    # 6. 触摸开关
    setup_touch_switch(hw, state)

    # 7. 行为监测(共用 streamer 的摄像头,输出检测框)
    fatigue_monitor = FatigueMonitor(
        state=state, detector=detector, streamer=streamer,
    )

    # 8. 儿童滞留监测
    child_monitor = ChildMonitor(
        state=state,
        dht22=hw.get('dht22'),
        mhz19b=hw.get('mhz19b'),
        air780=hw.get('air780'),
        db=db,
    )

    # 9. Flask
    app = create_app()
    init_api(state, db, streamer)

    # 10. WebSocket
    socketio = init_websocket(app, state)
    if socketio:
        start_push_thread(interval=1.0)

    # 11. 启动监测模块
    fatigue_monitor.start()
    child_monitor.start()

    # 12. ★ 传感器数据桥接线程 ★
    #     直接调用 test_*.py 验证通过的读取函数,每 2 秒推送 SystemState
    def _sensor_bridge():
        while True:
            try:
                # 温湿度
                r = _read_dht11()
                if r:
                    state.set_sensors(temp=r[0], hum=r[1])

                # CO2
                co2 = _read_co2()
                if co2 and co2 > 0:
                    state.set_sensors(co2=co2)

                # 光敏
                light_val = _read_light()
                if light_val is not None:
                    state.set_light(light_val)
            except Exception:
                pass
            time.sleep(2.0)

    threading.Thread(target=_sensor_bridge, daemon=True).start()
    print("[系统] 传感器桥接已启动 (DHT11 GPIO%d + CO2 %s + 光敏 PCF8591)" % (
        DHT_PIN, CO2_PORT))

    # 13. 数据库记录线程
    def _record_loop():
        while True:
            try:
                snap = state.get_snapshot()
                if snap['system_on'] and snap['driver_state'] not in ('off', 'noface'):
                    db.add_driving_record(
                        state=snap['driver_state'],
                        light_level=snap['light_value'],
                        temperature=snap['temperature'],
                        humidity=snap['humidity'],
                        co2=snap['co2'],
                    )
            except Exception:
                pass
            time.sleep(10.0)
    threading.Thread(target=_record_loop, daemon=True).start()

    # 14. 驾驶评分线程
    from core.score_monitor import start_score_monitor
    start_score_monitor(state)

    # 15. 疲劳语音报警(检测到 microsleep 时扬声器播报)
    from core.alarm_speaker import start_alarm_speaker
    start_alarm_speaker(state)

    # 16. 五个物理按钮 -> 切换详情界面(GPIO 4/5/6/12/13)
    if HAS_GPIO:
        BTN_PINS = {1: 4, 2: 5, 3: 6, 4: 12, 5: 13}
        BTN_VIEW = {1: 'score', 2: 'temp', 3: 'humidity', 4: 'co2', 5: 'light'}
        for _p in BTN_PINS.values():
            GPIO.setup(_p, GPIO.IN, pull_up_down=GPIO.PUD_UP)

        def _btn_loop():
            last = {p: 1 for p in BTN_PINS.values()}
            chg = {p: 0.0 for p in BTN_PINS.values()}
            while True:
                now = time.time()
                for num, pin in BTN_PINS.items():
                    try:
                        s = GPIO.input(pin)
                    except Exception:
                        continue
                    if s != last[pin] and now - chg[pin] > 0.05:
                        last[pin] = s
                        chg[pin] = now
                        if s == 0:                     # 按下(低电平)
                            view = BTN_VIEW[num]
                            cur = state.get_snapshot()['current_view']
                            state.set_view('dashboard' if cur == view else view)
                            print("[按钮] %d -> %s" % (num, state.current_view))
                time.sleep(0.01)

        threading.Thread(target=_btn_loop, daemon=True).start()
        print("[系统] 五按钮界面切换已启动 (GPIO 4/5/6/12/13)")

    print("=" * 55)
    print("  系统启动完成!")
    print("  仪表盘:http://localhost:%d" % FLASK_PORT)
    print("  按 Ctrl+C 退出")
    print("=" * 55)

    # 15. 启动 Flask
    try:
        if socketio:
            socketio.run(app, host=FLASK_HOST, port=FLASK_PORT, debug=False,
                         allow_unsafe_werkzeug=True)
        else:
            app.run(host=FLASK_HOST, port=FLASK_PORT, debug=False)
    except KeyboardInterrupt:
        print("\n[系统] 收到退出信号")
    finally:
        fatigue_monitor.stop()
        child_monitor.stop()
        streamer.stop()
        if hw.get('air780'):
            hw['air780'].close()
        if HAS_GPIO:
            try:
                GPIO.cleanup()
            except Exception:
                pass
        print("[系统] 资源已清理,安全退出。")


if __name__ == '__main__':
    main()
