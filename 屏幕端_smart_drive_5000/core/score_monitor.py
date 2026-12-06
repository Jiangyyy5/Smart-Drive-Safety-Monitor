#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""驾驶评分后台线程 — 从 SystemState 读驾驶状态+环境,算分写回 state。

app.py 里只需两行:
    from core.score_monitor import start_score_monitor
    start_score_monitor(state)
"""
import time
import threading

from core.risk_engine import DrivingRiskEngine

# driver_state -> 行为集合(供评分引擎)
STATE2ACTIVE = {
    'microsleep': {'Sleeping'},
    'distraction': {'Distracted'},
    'cellphone': {'Phone_Usage'},
}


def start_score_monitor(state, light_dark=100, interval=0.5):
    """启动评分线程。light_dark: 光敏(PCF8591 0-255)低于此判暗。"""
    engine = DrivingRiskEngine(light_dark=light_dark)

    def _loop():
        while True:
            try:
                snap = state.get_snapshot()
                if snap['system_on'] and snap['driver_state'] not in ('off', 'noface'):
                    active = STATE2ACTIVE.get(snap['driver_state'], set())
                    env = {'light': snap['light_value'], 'co2': snap['co2'],
                           'temperature': snap['temperature'], 'humidity': snap['humidity']}
                    r = engine.update(active, env)
                    state.set_driving_score(r['driving_score'], r['grade'],
                                            r['score_level'], r['factors'])
                else:
                    state.set_driving_score(100, 'A', 'green', {})
            except Exception:
                pass
            time.sleep(interval)

    threading.Thread(target=_loop, daemon=True).start()
    print("[系统] 驾驶评分已启动")
