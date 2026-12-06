#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
#  智能驾驶安全监测系统 — Flask 主应用
#  启动方式：python app.py
#  然后浏览器访问 http://[树莓派IP]:5000
# =============================================================================

import os
import sys
import time
import threading

from flask import Flask, render_template, send_from_directory

# ---- 配置 ----
from config import (
    FLASK_HOST, FLASK_PORT, SECRET_KEY,
    PIN_RGB_R, PIN_RGB_G, PIN_RGB_B, PIN_POWER, PIN_BUZZER, PIN_DHT22,
    BUZZER_ACTIVE_HIGH,
    MQTT_BROKER, MQTT_PORT, MQTT_USERNAME, MQTT_PASSWORD, MQTT_DEVICE_ID,
)

# ---- 硬件驱动 ----
from hardware.lcd1602 import LCD1602
from hardware.rgb_led import RGBLed
from hardware.buzzer import Buzzer
from hardware.dht22 import DHT22
from hardware.mhz19b import MHZ19B
from hardware.light_sensor import LightSensor
from hardware.air780 import Air780

# ---- 摄像头 ----
from camera.detector import Detector
from camera.streamer import VideoStreamer

# ---- 核心逻辑 ----
from core.state_manager import SystemState
from core.fatigue_monitor import FatigueMonitor
from core.child_monitor import ChildMonitor
from core.mqtt_client import MqttClient
from core.database import Database

# ---- API ----
from api.routes import api_bp, init_api
from api.websocket import init_websocket, start_push_thread


def create_app():
    """创建并配置 Flask 应用。"""
    app = Flask(__name__,
                template_folder='web/templates',
                static_folder='web/static')
    app.config['SECRET_KEY'] = SECRET_KEY

    # 注册 API 蓝图
    app.register_blueprint(api_bp, url_prefix='/api')

    # 主页路由
    @app.route('/')
    def index():
        """显示屏主页。"""
        return render_template('index.html')

    # 如果树莓派上有 eye_animation，映射该目录
    eye_path = '/home/pi/eye_animation'
    if os.path.exists(eye_path):
        @app.route('/eye_animation/<path:filename>')
        def eye_animation(filename):
            return send_from_directory(eye_path, filename)

    # 如果树莓派桌面上有 sphere_eye_demo.html
    sphere_eye_path = '/home/pi/Desktop/sphere_eye_demo.html'
    if os.path.exists(sphere_eye_path):
        @app.route('/sphere_eye')
        def sphere_eye():
            return send_from_directory('/home/pi/Desktop', 'sphere_eye_demo.html')

    return app


def init_hardware():
    """初始化所有硬件模块。返回硬件对象字典。
    在非树莓派环境（如开发机）上优雅降级。
    """
    hw = {}

    # ---- GPIO 初始化 ----
    try:
        import RPi.GPIO as GPIO
        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
        hw['gpio_available'] = True
        print("[初始化] GPIO 已初始化")
    except ImportError:
        print("[初始化] RPi.GPIO 不可用，将跳过 GPIO 功能（开发模式）")
        hw['gpio_available'] = False

    # ---- RGB-LED ----
    if hw.get('gpio_available'):
        try:
            hw['rgb_led'] = RGBLed(PIN_RGB_R, PIN_RGB_G, PIN_RGB_B)
            print("[初始化] RGB-LED 就绪")
        except Exception as e:
            print("[初始化] RGB-LED 失败: %s" % e)
    else:
        hw['rgb_led'] = None

    # ---- 蜂鸣器 ----
    if hw.get('gpio_available'):
        try:
            hw['buzzer'] = Buzzer(PIN_BUZZER, active_high=BUZZER_ACTIVE_HIGH)
            print("[初始化] 蜂鸣器就绪")
        except Exception as e:
            print("[初始化] 蜂鸣器失败: %s" % e)
    else:
        hw['buzzer'] = None

    # ---- LCD1602 ----
    try:
        hw['lcd'] = LCD1602()
        hw['lcd'].clear()
        print("[初始化] LCD1602 就绪")
    except Exception as e:
        print("[初始化] LCD1602 失败: %s（将仅使用网页显示）" % e)
        hw['lcd'] = None

    # ---- DHT22 ----
    try:
        hw['dht22'] = DHT22(pin=PIN_DHT22)
        hw['dht22'].start_reading(interval=2.0)
        print("[初始化] DHT22 就绪")
    except Exception as e:
        print("[初始化] DHT22 失败: %s" % e)
        hw['dht22'] = None

    # ---- MH-Z19B CO2 传感器 ----
    try:
        hw['mhz19b'] = MHZ19B()
        hw['mhz19b'].start_reading()  # 持续解析串口帧，默认 0.05s 间隔
        print("[初始化] CO2 传感器就绪")
    except Exception as e:
        print("[初始化] MH-Z19B 失败: %s" % e)
        hw['mhz19b'] = None

    # ---- 光敏传感器 ----
    try:
        hw['light_sensor'] = LightSensor()
        print("[初始化] 光敏传感器就绪")
    except Exception as e:
        print("[初始化] 光敏传感器失败: %s" % e)
        hw['light_sensor'] = None

    # ---- Air780 短信模块 ----
    try:
        hw['air780'] = Air780()
        hw['air780'].init()
        print("[初始化] Air780 短信模块就绪")
    except Exception as e:
        print("[初始化] Air780 失败: %s（短信功能将不可用）" % e)
        hw['air780'] = None

    return hw


def setup_touch_switch(hw, state):
    """设置触摸开关 GPIO 并启动轮询线程。"""
    if not hw.get('gpio_available'):
        print("[开关] GPIO 不可用，跳过触摸开关")
        return

    try:
        import RPi.GPIO as GPIO
        GPIO.setup(PIN_POWER, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    except Exception as e:
        print("[开关] 引脚配置失败: %s" % e)
        return

    # 去抖参数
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
                    print("[开关] 系统已 %s" % ('开启' if new_state else '关闭'))
            else:
                btn_count = 0
                btn_ready = True

            time.sleep(POLL_INTERVAL)

    t = threading.Thread(target=_button_loop, daemon=True)
    t.start()
    print("[开关] 触摸开关就绪 (GPIO%d)" % PIN_POWER)


def main():
    """主启动函数。"""
    print("=" * 55)
    print("  智能驾驶安全监测系统 v2.0")
    print("  启动中...")
    print("=" * 55)

    # 1. 初始化数据库
    db = Database()
    print("[系统] 数据库就绪")

    # 2. 初始化全局状态
    state = SystemState()

    # 3. 初始化硬件
    hw = init_hardware()

    # 4. 初始化摄像头视频流
    streamer = VideoStreamer(camera_id=0)
    streamer.start()

    # 5. 初始化 YOLO 检测器
    detector = Detector()

    # 6. 触摸开关已弃用：系统随 app.py 启动即视为运行（system_on 默认 True）
    # setup_touch_switch(hw, state)

    # 7. 初始化疲劳驾驶监测
    fatigue_monitor = FatigueMonitor(
        state=state,
        detector=detector,
        rgb_led=hw.get('rgb_led'),
        buzzer=hw.get('buzzer'),
        lcd=hw.get('lcd'),
    )

    # 8. 初始化儿童滞留监测
    child_monitor = ChildMonitor(
        state=state,
        dht22=hw.get('dht22'),
        mhz19b=hw.get('mhz19b'),
        air780=hw.get('air780'),
        db=db,
    )

    # 9. 创建 Flask 应用
    app = create_app()

    # 10. 注入 API 依赖
    init_api(state, db, streamer)

    # 11. 初始化 WebSocket
    socketio = init_websocket(app, state)
    if socketio:
        start_push_thread(interval=1.0)

    # 12. 启动监测模块
    fatigue_monitor.start()
    child_monitor.start()

    # 13. 启动环境传感器数据汇总线程（DHT22 + CO2 → state）
    def _sensor_loop():
        while True:
            try:
                dht = hw.get('dht22')
                co2_sensor = hw.get('mhz19b')
                temp, hum = dht.get_latest() if dht else (None, None)
                co2 = co2_sensor.get_latest() if co2_sensor else None
                if temp is not None or hum is not None or co2 is not None:
                    state.set_sensors(temp=temp, hum=hum, co2=co2)
            except Exception:
                pass
            time.sleep(1.0)
    threading.Thread(target=_sensor_loop, daemon=True).start()
    print("[系统] 环境传感器监测已启动")

    # 14. 启动 MQTT 云中转
    mqtt_client = MqttClient(
        broker=MQTT_BROKER,
        port=MQTT_PORT,
        username=MQTT_USERNAME,
        password=MQTT_PASSWORD,
        device_id=MQTT_DEVICE_ID,
        state=state,
    )
    mqtt_client.start()
    print("[系统] MQTT 云中转已启动")

    # 16. 启动光敏传感器线程
    if hw.get('light_sensor'):
        def _light_loop():
            while True:
                try:
                    val = hw['light_sensor'].read()
                    state.set_light(val)
                except Exception:
                    pass
                time.sleep(1.0)
        threading.Thread(target=_light_loop, daemon=True).start()
        print("[系统] 光敏传感器监测已启动")

    # 17. 启动传感器数据汇总线程（写入数据库）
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
            time.sleep(10.0)  # 每10秒记录一次
    threading.Thread(target=_record_loop, daemon=True).start()

    print("=" * 55)
    print("  系统启动完成！")
    print("  显示屏网页：http://localhost:%d" % FLASK_PORT)
    print("  小程序 API：http://[树莓派IP]:%d/api/" % FLASK_PORT)
    print("  按 Ctrl+C 退出")
    print("=" * 55)

    # 18. 启动 Flask 服务器
    try:
        if socketio:
            socketio.run(app, host=FLASK_HOST, port=FLASK_PORT, debug=False,
                         allow_unsafe_werkzeug=True)
        else:
            app.run(host=FLASK_HOST, port=FLASK_PORT, debug=False)
    except KeyboardInterrupt:
        print("\n[系统] 收到退出信号")
    finally:
        # 清理资源
        fatigue_monitor.stop()
        child_monitor.stop()
        streamer.stop()
        if hw.get('dht22'):
            hw['dht22'].stop()
        if hw.get('mhz19b'):
            hw['mhz19b'].stop()
        if mqtt_client:
            mqtt_client.stop()
        if hw.get('air780'):
            hw['air780'].close()
        if hw.get('buzzer'):
            hw['buzzer'].stop_alarm()
        if hw.get('rgb_led'):
            hw['rgb_led'].off()
            hw['rgb_led'].stop()
        if hw.get('lcd'):
            try:
                hw['lcd'].clear()
            except Exception:
                pass
        if hw.get('gpio_available'):
            try:
                import RPi.GPIO as GPIO
                GPIO.cleanup()
            except Exception:
                pass
        print("[系统] 资源已清理，程序退出。")


if __name__ == '__main__':
    main()
