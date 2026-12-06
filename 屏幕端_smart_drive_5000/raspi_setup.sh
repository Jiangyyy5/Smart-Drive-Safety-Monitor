#!/bin/bash
# =============================================================================
#  树莓派环境一键配置脚本
#  运行方式: chmod +x raspi_setup.sh && ./raspi_setup.sh
#  在树莓派上直接执行，自动安装所有依赖
# =============================================================================
set -e

echo "=========================================="
echo "  智能驾驶安全监测系统 — 环境配置"
echo "=========================================="
echo ""

# ---------- 1. 系统包更新 ----------
echo "[1/6] 更新系统包列表..."
sudo apt update -y

# ---------- 2. 安装系统级依赖 ----------
echo ""
echo "[2/6] 安装系统依赖..."
sudo apt install -y \
    python3-pip \
    python3-dev \
    python3-smbus \
    python3-serial \
    python3-rpi.gpio \
    i2c-tools \
    v4l-utils \
    sox \
    alsa-utils \
    espeak

# ---------- 3. 启用 I2C 和串口 ----------
echo ""
echo "[3/6] 配置硬件接口..."

# 启用 I2C
if ! grep -q "^dtparam=i2c_arm=on" /boot/config.txt 2>/dev/null; then
    echo "dtparam=i2c_arm=on" | sudo tee -a /boot/config.txt
    echo "  I2C 已启用"
else
    echo "  I2C 已处于启用状态"
fi

# 启用串口（用于 MH-Z19B）
if ! grep -q "^enable_uart=1" /boot/config.txt 2>/dev/null; then
    echo "enable_uart=1" | sudo tee -a /boot/config.txt
    echo "  串口已启用"
else
    echo "  串口已处于启用状态"
fi

# 禁用蓝牙（释放硬件串口给 GPIO 使用）
if ! grep -q "^dtoverlay=disable-bt" /boot/config.txt 2>/dev/null; then
    echo "dtoverlay=disable-bt" | sudo tee -a /boot/config.txt
    echo "  蓝牙已禁用（释放 /dev/ttyAMA0）"
else
    echo "  蓝牙已处于禁用状态"
fi

# 将当前用户加入所需组
sudo usermod -a -G i2c,spi,gpio,dialout $USER 2>/dev/null || true

# ---------- 4. 安装 Python 库 ----------
echo ""
echo "[4/6] 安装 Python 依赖..."

# DHT22 温湿度传感器（新版 + 旧版 fallback）
pip3 install --break-system-packages \
    adafruit-circuitpython-dht \
    Adafruit-DHT \
    2>/dev/null || pip3 install --user \
    adafruit-circuitpython-dht \
    Adafruit-DHT

# 系统级包单独安装（避免 --break-system-packages 问题）
sudo apt install -y python3-pigpio 2>/dev/null || true

# 其他纯 Python 库
pip3 install --break-system-packages \
    pyserial \
    smbus2 \
    flask \
    flask-socketio \
    opencv-python-headless \
    ultralytics \
    2>/dev/null || pip3 install --user \
    pyserial \
    smbus2 \
    flask \
    flask-socketio \
    opencv-python-headless \
    ultralytics

echo "  Python 库安装完成"

# ---------- 5. 检测 I2C 设备 ----------
echo ""
echo "[5/6] 扫描 I2C 总线设备..."
if i2cdetect -y 1 2>/dev/null; then
    echo "  (应在 0x27 和 0x48 处看到设备)"
else
    echo "  警告：无法扫描 I2C 总线，请确认 I2C 已启用"
fi

# ---------- 6. 验证串口 ----------
echo ""
echo "[6/6] 检查串口设备..."
echo "  可用串口："
ls -la /dev/ttyAMA* /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo "  (未检测到串口设备)"

echo ""
echo "=========================================="
echo "  配置完成！"
echo "  注意：如果修改了 /boot/config.txt，"
echo "  需要重启树莓派: sudo reboot"
echo "=========================================="
echo ""
echo "  重启后运行传感器测试:"
echo "    python3 test_sensors.py"
echo ""
