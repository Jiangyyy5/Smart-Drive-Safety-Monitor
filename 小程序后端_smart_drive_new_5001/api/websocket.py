#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WebSocket 事件处理 — 实时推送状态到网页。

使用 Flask-SocketIO 实现。
网页端通过 Socket.IO 客户端连接，实时接收状态更新。
"""

import time
import threading

try:
    from flask_socketio import SocketIO, emit
    HAS_SOCKETIO = True
except ImportError:
    HAS_SOCKETIO = False
    print("[WebSocket] 未安装 flask-socketio，实时推送不可用")


socketio = None  # 由 app.py 初始化
state = None     # 由 app.py 注入


def init_websocket(app, _state):
    """初始化 SocketIO 并注入依赖。"""
    global socketio, state
    state = _state
    if HAS_SOCKETIO:
        socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')
        _register_handlers()
        return socketio
    return None


def _register_handlers():
    """注册 WebSocket 事件处理。"""
    if socketio is None:
        return

    @socketio.on('connect')
    def handle_connect():
        print("[WebSocket] 客户端已连接")
        # 连接后立即推送当前状态
        if state:
            emit('state_change', state.get_snapshot())
            emit('sensor_update', state.get_sensor_data())

    @socketio.on('disconnect')
    def handle_disconnect():
        print("[WebSocket] 客户端已断开")

    @socketio.on('get_status')
    def handle_get_status():
        if state:
            emit('state_change', state.get_snapshot())

    @socketio.on('get_sensors')
    def handle_get_sensors():
        if state:
            emit('sensor_update', state.get_sensor_data())


def start_push_thread(interval=1.0):
    """启动后台推送线程：定时广播状态到所有 WebSocket 客户端。"""
    if socketio is None or state is None:
        return None

    def _push_loop():
        last_state = None
        last_sensor_time = 0
        while True:
            try:
                snap = state.get_snapshot()
                # 仅在状态变化时推送
                current_state = snap['driver_state']
                if current_state != last_state:
                    socketio.emit('state_change', snap)
                    last_state = current_state

                # 传感器数据每秒推送一次
                now = time.time()
                if now - last_sensor_time >= 1.0:
                    socketio.emit('sensor_update', state.get_sensor_data())
                    last_sensor_time = now

                # 报警即时推送
                if snap['stranding_alarm'] and snap['latest_alarm']:
                    socketio.emit('alarm_trigger', snap['latest_alarm'])

                time.sleep(0.5)
            except Exception as e:
                print("[WebSocket推送] 异常: %s" % e)
                time.sleep(1)

    t = threading.Thread(target=_push_loop, daemon=True)
    t.start()
    return t
