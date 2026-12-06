#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""疲劳语音报警 — 检测到微睡(microsleep)时用扬声器播报。

依赖 test_speaker.py(需放在 smart_drive/ 根目录或可导入路径)。
app.py 里两行启用:
    from core.alarm_speaker import start_alarm_speaker
    start_alarm_speaker(state)
"""
import time
import threading

try:
    from test_speaker import say
    HAS_SPEAKER = True
except Exception as e:                     # 无 USB 声卡等情况:安全降级,不影响主程序
    HAS_SPEAKER = False
    print("[语音] 扬声器不可用,疲劳语音报警关闭:", e)

# 疲劳提醒文案(可按需修改/轮换)
SLEEP_TEXTS = [
    "检测到疲劳驾驶，请立即靠边休息",
    "您已进入疲劳状态，请勿继续驾驶",
    "注意！请打起精神，安全第一",
]
COOLDOWN = 6.0     # 两次语音最小间隔(秒),避免连续轰炸


def start_alarm_speaker(state):
    if not HAS_SPEAKER:
        print("[语音] 疲劳报警未启用(扬声器不可用)")
        return

    speaking = {"on": False}
    idx = {"i": 0}

    def _play():
        speaking["on"] = True
        try:
            text = SLEEP_TEXTS[idx["i"] % len(SLEEP_TEXTS)]
            print("[语音] 触发疲劳报播:", text)
            say(text)                                       # 只语音,不滴声
            idx["i"] += 1
        except Exception as e:
            print("[语音] 播报异常:", e)
        finally:
            speaking["on"] = False

    def _loop():
        last = 0.0
        while True:
            try:
                snap = state.get_snapshot()
                now = time.time()
                if (snap['system_on'] and snap['driver_state'] == 'microsleep'
                        and not speaking["on"] and now - last > COOLDOWN):
                    last = now
                    threading.Thread(target=_play, daemon=True).start()
            except Exception:
                pass
            time.sleep(0.3)

    threading.Thread(target=_loop, daemon=True).start()
    print("[语音] 疲劳语音报警已启动")
