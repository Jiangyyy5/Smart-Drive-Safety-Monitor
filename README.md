# 智能驾驶安全监测系统

**Smart Drive Safety Monitor**

基于树莓派的智能驾驶安全监测系统，集成驾驶行为识别、车内环境监测、驾驶风险评分和报警通知，通过车载屏幕与微信小程序提供实时交互。

## 功能概览

| 功能 | 说明 |
| --- | --- |
| 驾驶行为识别 | 基于 ONNX 模型识别饮水、进食、使用手机、睡眠、打哈欠和吸烟等行为 |
| 驾驶风险评分 | 结合驾驶行为持续情况、光照、CO₂ 和温湿度计算风险等级与评分 |
| 环境监测 | 采集并展示温度、湿度、CO₂ 浓度和光敏 ADC 数据 |
| 车载显示 | 展示行为检测画面、驾驶评分、环境指标及眨眼动画 |
| 报警通知 | 疲劳语音提醒、停车环境异常监测与 Air780 短信通知 |
| 小程序交互 | 系统状态、摄像头快照、报警记录、历史记录与家庭成员管理 |
| 数据存储与传输 | SQLite 保存业务数据，MQTT 传输状态、环境数据和报警消息 |

## 系统组成

| 模块 | 目录 | 默认端口 | 主要职责 |
| --- | --- | --- | --- |
| 车载屏幕端 | [屏幕端_smart_drive_5000](./屏幕端_smart_drive_5000/) | 5000 | 行为识别、车载显示、风险评分、环境采集与报警 |
| 小程序后端 | [小程序后端_smart_drive_new_5001](./小程序后端_smart_drive_new_5001/) | 5001 | HTTP 接口、MQTT 发布、硬件监测与数据存储 |
| 微信小程序 | [小程序前端_miniprogram](./小程序前端_miniprogram/) | — | 页面交互、HTTP 请求与 MQTT 消息接收 |

两个后端分别维护状态和数据库。屏幕端检测结果当前不自动同步至小程序后端。

## 目录结构

```text
.
├── README.md
├── 屏幕端_smart_drive_5000/
│   ├── app.py                  # 应用入口与模块初始化
│   ├── config.py               # 服务、硬件与阈值配置
│   ├── api/                    # HTTP 接口与 SocketIO 推送
│   ├── camera/                 # 摄像头采集与行为检测
│   ├── core/                   # 状态管理、评分、监测、报警与数据库
│   ├── hardware/               # 硬件驱动
│   ├── web/                    # 车载网页
│   ├── vision_onnx.py          # ONNX 推理封装
│   ├── behavior_dms6.onnx      # 六类行为模型
│   ├── behavior.onnx           # 备用行为模型
│   ├── best.pt                 # PyTorch 模型
│   ├── raspi_setup.sh          # 树莓派环境配置脚本
│   └── test_*.py               # 硬件调试与语音支持
├── 小程序后端_smart_drive_new_5001/
│   ├── app.py                  # 后端入口
│   ├── config.py               # 模型、硬件与 MQTT 配置
│   ├── requirements.txt        # Python 依赖
│   ├── api/                    # 业务接口
│   ├── core/                   # 监测、状态、MQTT 与数据库
│   ├── camera/                 # YOLO 检测与视频流
│   ├── hardware/               # 硬件驱动
│   └── web/                    # 网页界面
└── 小程序前端_miniprogram/
    ├── app.js                  # 全局状态与 MQTT 连接
    ├── app.json                # 页面与导航配置
    ├── pages/                  # 登录、注册、仪表盘、摄像头等页面
    ├── utils/api.js            # HTTP 接口封装
    ├── utils/mqtt.js           # MQTT over WebSocket 客户端
    └── static/                 # 图标资源
```

## 技术栈

- **服务端：** Python、Flask、Flask-SocketIO、SQLite。
- **视觉识别：** OpenCV、NumPy、ONNX Runtime（屏幕端）、Ultralytics YOLO（小程序后端）。
- **通信：** HTTP、SocketIO、MQTT、MQTT over WebSocket、串口 AT 指令。
- **小程序：** JavaScript、WXML、WXSS。
- **硬件：** 树莓派、USB 摄像头、温湿度传感器、CO₂ 传感器、PCF8591、USB 声卡及扬声器、Air780；部分模块支持 RGB LED、蜂鸣器与 LCD1602。

## 部署与运行

以下命令在树莓派的对应目录中执行。运行环境需启用 I²C、串口和摄像头，并具备相应设备访问权限。

### 1. 配置参数

| 位置 | 配置项 |
| --- | --- |
| 两个后端的 `config.py` | GPIO、I²C 地址、串口、模型路径、报警阈值与 `SECRET_KEY` |
| 屏幕端 `app.py` | 实际使用的 DHT11 引脚与 CO₂ 串口 |
| 小程序后端 `config.py` | MQTT 服务地址、端口、设备标识、`MQTT_USERNAME` 与 `MQTT_PASSWORD` |
| 小程序 `app.js` | `serverUrl`、MQTT 服务地址、`username`、`password` 与订阅话题 |
| 屏幕端 `test_speaker.py` | 声卡编号和 `edge-tts` 可执行文件路径 |

MQTT 账号密码使用 `YOUR_MQTT_USERNAME` 和 `YOUR_MQTT_PASSWORD` 占位。运行前分别在后端与小程序中配置有效凭据，并确保设备标识与话题对应。

### 2. 车载屏幕端

```bash
cd 屏幕端_smart_drive_5000
python3 -m pip install flask flask-socketio opencv-python numpy onnxruntime pyserial
python3 app.py
```

- GPIO 与 I²C 需另行安装适配设备的 `RPi.GPIO` 和 `smbus`，并确保运行应用的 Python 环境可导入。
- 模型按 `behavior_dms6.onnx` → `behavior.onnx` → `best.onnx` 的顺序查找。
- 语音功能依赖 `edge-tts`、`mpg123`、`amixer`、`aplay`，备用语音使用 `espeak`。`test_speaker.py` 被报警模块调用，需保留。
- `raspi_setup.sh` 需按目标系统调整；脚本未包含全部 ONNX 和语音依赖。

访问地址：`http://<树莓派IP>:5000`，树莓派本机可使用 `http://localhost:5000`。

### 3. 小程序后端

准备与 `CLASS_MAP` 匹配的模型，放置于后端目录或通过 `config.py` 的 `MODEL_PATH` 指定路径。默认的后端目录中未附带 `best.pt`；屏幕端同名模型需核对类别后复用。

```bash
cd 小程序后端_smart_drive_new_5001
python3 -m pip install -r requirements.txt
python3 app.py
```

### 4. 微信小程序

1. 使用微信开发者工具导入 `小程序前端_miniprogram/` 并配置 AppID。
2. 在 `app.js` 中配置后端地址与 MQTT 连接参数。
3. 设置 `demoMode`：`true` 为演示模式，`false` 为连接模式。
4. 配置运行环境所需的请求与 WebSocket 域名，确认手机能够访问后端 HTTP 接口。

实时状态通过 MQTT 接收，摄像头页面通过 HTTP 刷新 `/api/snapshot`。视频和业务接口需要独立确认 HTTP 网络可达性。

## 使用说明

- **硬件资源：** 两个后端会访问摄像头、串口和 GPIO，应分别验证后再配置并行运行。5001 的视频流与疲劳监测分别打开摄像头 0；其 RGB 红色通道与温湿度传感器均使用 GPIO17，需按接线调整。
- **传感器协议：** 屏幕端按 DHT11 读取温湿度，CO₂ 使用 `0x2C` 开头的六字节连续数据帧；需与实际设备匹配。
- **演示数据：** 屏幕网页在接口连接失败约 10 秒后自动展示模拟数据。小程序登录、注册保留本地放行逻辑，历史页使用本地记录或示例数据，注意力与头部角度为模拟指标；`demoMode=false` 不会关闭这些逻辑。
- **报警配置：** 后端停车监测与小程序运行时环境报警采用不同条件和阈值。短信需配置监护人手机号，并提供可用的 Air780、SIM 卡和网络。

## 项目成员

姜妍、张乐乐、刘佳妮、武梦绮、袁嘉蔚。