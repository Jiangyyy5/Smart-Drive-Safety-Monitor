#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
#  全局配置 — 智能驾驶安全监测系统
# =============================================================================

import os

# ---- 路径 ----
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, 'best.pt')
DB_PATH = os.path.join(BASE_DIR, 'data', 'system.db')

# ---- Flask 服务器 ----
FLASK_HOST = '0.0.0.0'
FLASK_PORT = 5001
SECRET_KEY = 'your-secret-key-change-in-production'

# ---- GPIO 引脚 (BCM编号) ----
PIN_RGB_R = 17          # RGB-LED 红色通道
PIN_RGB_G = 18          # RGB-LED 绿色通道
PIN_RGB_B = 27          # RGB-LED 蓝色通道
PIN_POWER = 22          # 触摸开关（系统总开关）
PIN_BUZZER = 24         # 有源蜂鸣器
PIN_DHT22 = 17          # DHT11 温湿度传感器 (GPIO17=11脚)

# ---- I2C 地址 ----
LCD_ADDR = 0x27         # LCD1602 (PCF8574)
PCF_ADDR = 0x48         # PCF8591 AD/DA 转换器

# ---- 串口 ----
AIR780_PORT = '/dev/ttyUSB0'   # Air780 通信模块 USB 串口
AIR780_BAUDRATE = 115200
MHZ19B_PORT = '/dev/serial0'   # CO2 传感器 (树莓派串口)
MHZ19B_BAUDRATE = 9600

# ---- MQTT 云中转 (EMQX) ----
MQTT_BROKER = 's0814e1e.ala.cn-hangzhou.emqxsl.cn'
MQTT_PORT = 8883                # TLS 端口（树莓派端）
MQTT_USERNAME = 'YOUR_MQTT_USERNAME'
MQTT_PASSWORD = 'YOUR_MQTT_PASSWORD'
MQTT_DEVICE_ID = 'car-001'      # 设备唯一 ID
MQTT_TOPIC_SENSORS = 'car/{}/sensors'
MQTT_TOPIC_STATUS  = 'car/{}/status'
MQTT_TOPIC_ALARM   = 'car/{}/alarm'

# ---- 蜂鸣器极性 ----
BUZZER_ACTIVE_HIGH = True   # 高电平触发

# ---- YOLO 检测 ----
CONF_THRESHOLD = 0.5

# ---- 状态颜色 (0xRRGGBB) ----
COLOR_WHITE  = 0xFFFFFF
COLOR_GREEN  = 0x00FF00
COLOR_YELLOW = 0xFFFF00
COLOR_ORANGE = 0xFF7800
COLOR_RED    = 0xFF0000

# ---- 儿童滞留报警阈值 ----
TEMP_THRESHOLD_HIGH = 35.0    # 温度上限 (°C)
TEMP_THRESHOLD_LOW  = 10.0    # 温度下限 (°C)
CO2_THRESHOLD       = 1500    # CO2 浓度上限 (ppm)
STRANDING_TIMEOUT   = 300     # 滞留超时 (秒)，5分钟

# ---- 光敏传感器：昼夜判断阈值 ----
LIGHT_DAY_THRESHOLD = 100     # ADC 值 > 此值判定为白天

# ---- LCD 状态表 ----
STATE_TABLE = {
    'neutral':     ("Neutral",       COLOR_GREEN,  'normal'),
    'distraction': ("Distraction",   COLOR_YELLOW, 'slow'),
    'cellphone':   ("Cellphone Use", COLOR_ORANGE, 'slow'),
    'microsleep':  ("Microsleep",    COLOR_RED,    'fast'),
    'noface':      ("No face!",      COLOR_WHITE,  'off'),
    'off':         ("System OFF",    None,         'off'),
}

# ---- YOLO 类别映射 (best.pt 类别名 -> 内部状态键) ----
CLASS_MAP = {
    'neutral':       'neutral',
    'safe driving':  'neutral',
    'normal':        'neutral',
    'distraction':   'distraction',
    'distracted':    'distraction',
    'cellphone':     'cellphone',
    'cellphone use': 'cellphone',
    'phone':         'cellphone',
    'using phone':   'cellphone',
    'microsleep':    'microsleep',
    'drowsy':        'microsleep',
    'sleep':         'microsleep',
    'sleeping':      'microsleep',
    'fatigue':       'microsleep',
}

# ---- 网页显示文字 ----
DISPLAY_MESSAGES = {
    'off':         '系统已关闭',
    'noface':      '未检测到人脸',
    'neutral':     '正常驾驶，请保持安全车速',
    'distraction': '检测到分心驾驶！请集中注意力！',
    'cellphone':   '检测到使用手机！请勿使用手机！',
    'microsleep':  '⚠ 检测到疲劳/微睡！请立即休息！危险！',
}

NIGHT_PREFIX = '夜晚驾驶，请注意安全：'

# ---- 儿童滞留短信模板 ----
SMS_TEMPLATE = (
    "【儿童滞留警报】检测到车内可能有儿童滞留！"
    "车内温度：{temp}°C，湿度：{hum}%，CO2浓度：{co2}ppm。请立即查看！"
)
