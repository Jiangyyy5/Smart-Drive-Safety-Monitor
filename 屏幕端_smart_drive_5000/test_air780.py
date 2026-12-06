#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Air780 4G通信模块测试
   接线: USB数据线插入树莓派任意USB口
         SIM卡插入模块卡槽
   串口: /dev/ttyUSB0 (或 /dev/ttyACM0), 波特率115200
"""

import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import AIR780_PORT, AIR780_BAUDRATE

print("=" * 40)
print("  Air780 4G 通信模块")
print("=" * 40)

# ---- 查找串口设备 ----
port = None
if os.path.exists(AIR780_PORT):
    port = AIR780_PORT
else:
    for dev in ['/dev/ttyACM0', '/dev/ttyUSB1', '/dev/ttyUSB2']:
        if os.path.exists(dev):
            port = dev
            break

if port is None:
    print("")
    print("读取失败")
    print("未找到USB串口设备")
    print("请确认: USB线已插入 / 模块已通电")
    sys.exit(1)

print("  端口: %s" % port)

# ---- 打开串口 ----
try:
    import serial
    ser = serial.Serial(port=port, baudrate=AIR780_BAUDRATE, timeout=3.0)
except Exception as e:
    print("")
    print("读取失败")
    print("串口打开失败: %s" % e)
    sys.exit(1)

# ---- AT 握手测试 ----
ser.write(b'AT\r\n')
time.sleep(0.5)
resp = ser.read(128).decode('utf-8', errors='ignore')

if 'OK' not in resp:
    print("")
    print("读取失败")
    print("AT 握手无响应")
    print("请检查: 模块是否上电 / SIM卡是否插入")
    ser.close()
    sys.exit(1)

print("  模块响应: OK")

# ---- 信号强度 ----
ser.write(b'AT+CSQ\r\n')
time.sleep(0.5)
csq = ser.read(64).decode('utf-8', errors='ignore')
if '+CSQ' in csq:
    # 解析信号值 (0-31, 越大越好)
    print("  %s" % csq.strip())

# ---- 运营商 ----
ser.write(b'AT+COPS?\r\n')
time.sleep(0.5)
cops = ser.read(64).decode('utf-8', errors='ignore')
if '+COPS' in cops and cops.strip() != '+COPS: 0':
    print("  %s" % cops.strip())

# ---- 模块信息 ----
ser.write(b'ATI\r\n')
time.sleep(0.5)
info_resp = ser.read(128).decode('utf-8', errors='ignore')
for line in info_resp.strip().split('\n'):
    line = line.strip()
    if line and line != 'OK' and 'ATI' not in line:
        print("  模块: %s" % line)

# ---- 短信发送测试 (PDU 模式中文) ----
print("")
print("  正在发送短信...")
phone = "18511919178"
msg = "【警报】车内环境异常！请立即查看车辆情况！车内是否有儿童滞留！详情请打开微信“行驻智守”小程序查看~"

def build_pdu(phone, message):
    """构造 SMS-SUBMIT PDU (UCS2 编码，支持中文)"""
    # SMSC: 00 = 使用 SIM 卡默认短信中心
    smsc = '00'
    # First Octet: SMS-SUBMIT, 相对有效期格式
    fo = '11'
    # Message Reference: 00 (由模块自动填充)
    mr = '00'
    # 目标号码 BCD 编码 (半字节交换)
    padded = phone + 'F' * (len(phone) % 2)
    da_bcd = ''.join(padded[i+1] + padded[i] for i in range(0, len(padded), 2))
    da_len = '%02X' % len(phone)       # 号码位数 (不含 F 填充)
    da_type = '81'                       # 国内号码格式 (中国)
    da = da_len + da_type + da_bcd
    # PID: 00  (普通)
    pid = '00'
    # DCS: 08 = UCS2 (16-bit, 支持中文)
    dcs = '08'
    # VP: AA = 4 天有效期
    vp = 'AA'
    # 消息内容 UCS2 (UTF-16BE) 编码
    ud_hex = message.encode('utf-16-be').hex().upper()
    udl = '%02X' % (len(ud_hex) // 2)    # 用户数据长度 (字节数)
    # 组装 PDU (不含 SMSC 头部)
    pdu_body = fo + mr + da + pid + dcs + vp + udl + ud_hex
    # CMGS 的长度参数 = PDU body 字节数
    pdu_len = len(pdu_body) // 2
    return smsc + pdu_body, pdu_len

pdu_str, pdu_len = build_pdu(phone, msg)
print("  PDU 长度: %d 字节" % pdu_len)

# 1. 切换到 PDU 模式
ser.write(b'AT+CMGF=0\r\n')
time.sleep(0.5)
r1 = ser.read(128).decode('utf-8', errors='ignore')
print("  CMGF: %s" % r1.strip().replace('\r\n',' | '))

# 2. 指定 PDU 长度，等待 > 提示符
ser.write(b'AT+CMGS=%d\r\n' % pdu_len)
time.sleep(1)
wait_start = time.time()
prompt_data = b''
while time.time() - wait_start < 5:
    if ser.in_waiting:
        prompt_data += ser.read(ser.in_waiting)
        if b'>' in prompt_data:
            break
    time.sleep(0.1)
print("  CMGS提示: %s" % prompt_data.decode('utf-8', errors='ignore').strip().replace('\r\n',' | '))

if b'>' not in prompt_data:
    print("  未收到 > 提示符，短信发送中止")
else:
    # 3. 发送 PDU 字符串 + Ctrl+Z
    ser.write((pdu_str + '\x1A').encode())
    time.sleep(5)
    sms_resp = ser.read(256).decode('utf-8', errors='ignore')
    print("  发送响应: %s" % sms_resp.strip().replace('\r\n',' | '))

    if 'OK' in sms_resp:
        print("  短信已发送到 %s" % phone)
    elif 'ERROR' in sms_resp:
        print("  短信发送失败: %s" % sms_resp.strip())
    else:
        print("  短信响应异常: %s" % sms_resp.strip())

ser.close()

print("")
print("读取成功")
