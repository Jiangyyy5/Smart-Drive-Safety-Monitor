#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
risk_engine.py — 驾驶评分算法(见设计文档 算法一)

用法:
    from risk_engine import DrivingRiskEngine
    eng = DrivingRiskEngine()
    r = eng.update(active_names={"Phone_Usage"}, env={"co2":1200,"light":30,
                                                      "temperature":31,"humidity":60})
    # r -> {"driving_score":.., "score_level":"orange", "factors":{...}, ...}

设计要点:
    - 每类行为按名字维护 EWMA 驻留占比(0-1),再加权成疲劳/分心/行为/合规/情绪五路风险
    - 环境(照度/CO2/热指数)作为"警觉相关项"的乘性放大因子
    - 瞬时风险 R_inst 再做 EWMA 平滑 -> 分数 = 100*(1-R)
    参考文献: PERCLOS[Dinges&Grace1998], 分心[Klauer2006], CO2认知[Satish2012],
              热指数[Rothfusz1990], 融合思路[Bergasa2006]
"""
import time
import math

# 分级阈值(R 越大越危险)
_LEVELS = [(0.30, "green"), (0.50, "yellow"), (0.75, "orange")]
COLOR_HEX = {"green": "#00FF00", "yellow": "#FFFF00", "orange": "#FF7800", "red": "#FF0000"}
# 主状态严重度排序(高->低),用于挑"最严重"行为
SEVERITY = ["Sleeping", "Drinking", "smoking", "Phone_Usage", "Distracted", "Eating", "Yawning"]


def _clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def heat_index_c(T, RH):
    """NWS/Rothfusz 热指数,输入摄氏度+相对湿度%,返回体感温度(℃)。"""
    if T is None or RH is None:
        return T if T is not None else 25.0
    Tf = T * 9 / 5 + 32
    if Tf < 80:
        return T
    HIf = (-42.379 + 2.04901523 * Tf + 10.14333127 * RH - 0.22475541 * Tf * RH
           - 6.83783e-3 * Tf * Tf - 5.481717e-2 * RH * RH + 1.22874e-3 * Tf * Tf * RH
           + 8.5282e-4 * Tf * RH * RH - 1.99e-6 * Tf * Tf * RH * RH)
    return (HIf - 32) * 5 / 9


class DrivingRiskEngine:
    def __init__(self, tau_dwell=3.0, tau_risk=3.0, light_dark=40.0):
        # tau_dwell/tau_risk: EWMA 时间常数(秒);light_dark: 照度(%)低于此判夜间
        self.tau_dwell = tau_dwell
        self.tau_risk = tau_risk
        self.light_dark = light_dark
        self.dwell = {}
        self.R = 0.0
        self.last = None
        # 行程累计
        self.trip_start = time.time()
        self.risk_area = 0.0
        self.red_events = 0
        self._last_level = "green"

    @staticmethod
    def _ewma(prev, target, dt, tau):
        a = 1 - math.exp(-dt / max(tau, 1e-3))
        return prev + (target - prev) * a

    def _level(self, R):
        for thr, name in _LEVELS:
            if R < thr:
                return name
        return "red"

    def update(self, active_names, env=None, now=None):
        env = env or {}
        now = now or time.time()
        dt = 0.1 if self.last is None else _clamp(now - self.last, 1e-3, 2.0)
        self.last = now

        # 1) 每类驻留占比 EWMA
        for n in set(self.dwell) | set(active_names):
            tgt = 1.0 if n in active_names else 0.0
            self.dwell[n] = self._ewma(self.dwell.get(n, 0.0), tgt, dt, self.tau_dwell)
        g = lambda n: self.dwell.get(n, 0.0)

        # 2) 五路风险归一化
        r_fat = _clamp(max(g("Sleeping"), 0.6 * g("Yawning")))
        r_dis = _clamp(g("Distracted") + 0.6 * g("Phone_Usage"))
        r_beh = _clamp(1.0 * g("Drinking") + 0.8 * g("Phone_Usage")
                       + 0.7 * g("smoking") + 0.5 * g("Eating"))
        r_belt = _clamp(float(env.get("seatbelt_off", 0.0)))   # 0/1,接安全带模型后传入
        r_emo = _clamp(float(env.get("agitated", 0.0)))        # 情绪模型激动概率

        # 3) 环境调制(乘在警觉相关项上)
        L = env.get("light")
        c = env.get("co2")
        T = env.get("temperature")
        RH = env.get("humidity")
        k_night = (1 + 0.3 * _clamp((self.light_dark - L) / self.light_dark)) if L is not None else 1.0
        k_co2 = 1 + 0.3 * _clamp(((c if c else 400) - 1000) / 1500.0)
        HI = heat_index_c(T, RH)
        k_therm = 1 + 0.2 * _clamp((HI - 27) / 10.0)
        k = k_night * k_co2 * k_therm

        # 4) 融合 + 平滑
        R_inst = _clamp(k * (0.45 * r_fat + 0.30 * r_dis)
                        + 0.15 * r_beh + 0.20 * r_belt + 0.10 * r_emo)
        self.R = self._ewma(self.R, R_inst, dt, self.tau_risk)

        # 5) 行程累计
        self.risk_area += self.R * dt
        level = self._level(self.R)
        if level == "red" and self._last_level != "red":
            self.red_events += 1
        self._last_level = level

        score = round(100 * (1 - self.R))
        grade = "A" if score >= 85 else "B" if score >= 70 else "C" if score >= 55 else "D"
        return {
            "driving_score": score,
            "grade": grade,
            "score_level": level,
            "score_color": COLOR_HEX[level],
            "risk": round(self.R, 3),
            "factors": {"fatigue": round(r_fat, 2), "distraction": round(r_dis, 2),
                        "behavior": round(r_beh, 2), "seatbelt": round(r_belt, 2),
                        "emotion": round(r_emo, 2)},
            "env_mult": {"night": round(k_night, 2), "co2": round(k_co2, 2),
                         "thermal": round(k_therm, 2)},
            "heat_index": round(HI, 1),
        }

    def dominant(self, active_names):
        """挑最严重的行为名(用于前端主状态显示),无则 None。"""
        for n in SEVERITY:
            if n in active_names:
                return n
        return None

    def trip_summary(self):
        dur = max(1e-3, time.time() - self.trip_start)
        avg = self.risk_area / dur
        grade = "A" if avg < 0.15 else "B" if avg < 0.30 else "C" if avg < 0.50 else "D"
        return {"trip_score": round(100 * (1 - avg)), "grade": grade,
                "red_events": self.red_events, "minutes": round(dur / 60, 1)}
