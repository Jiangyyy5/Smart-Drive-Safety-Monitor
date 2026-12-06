#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""YOLO 驾驶员状态检测器 —— 用 onnxruntime 跑 behavior 模型(不依赖 ultralytics)。

自动选模型:优先 behavior_dms6.onnx(6类),没有再用 behavior.onnx。
自动选类名:按模型输出通道数判断是 6 类还是 8 类。

接口不变:
    detector = Detector()
    state_key, annotated_frame = detector.detect(frame)
"""
import os
import cv2

from vision_onnx import YoloOnnx   # 需 vision_onnx.py 在 smart_drive/ 根目录

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 按优先级找模型文件(第一个存在的就用)
MODEL_CANDIDATES = ["behavior_dms6.onnx", "behavior.onnx", "best.onnx"]
CONF = 0.35

# 6 类(DMS)
CLASS_NAMES_6 = {0: "Drinking", 1: "Eating", 2: "Phone_Usage",
                 3: "Sleeping", 4: "Yawning", 5: "smoking"}
# 8 类(合并了 SafeDriving/Distracted)
CLASS_NAMES_8 = {0: "Drinking", 1: "Eating", 2: "Phone_Usage", 3: "Sleeping",
                 4: "Yawning", 5: "smoking", 6: "SafeDriving", 7: "Distracted"}

# 行为类 -> SystemState 的 driver_state(6/8 类通用)
CLASS2STATE = {"Sleeping": "microsleep", "Yawning": "microsleep",
               "Distracted": "distraction",
               "Phone_Usage": "cellphone", "Drinking": "cellphone",
               "Eating": "cellphone", "smoking": "cellphone",
               "SafeDriving": "neutral"}
SEVERITY = ["microsleep", "cellphone", "distraction", "neutral"]  # 越靠前越优先


def _find_model():
    for name in MODEL_CANDIDATES:
        p = os.path.join(_ROOT, name)
        if os.path.exists(p):
            return p
    return os.path.join(_ROOT, MODEL_CANDIDATES[0])


class Detector:
    def __init__(self, model_path=None, conf=CONF):
        self.model = None
        self.names = CLASS_NAMES_6
        model_path = model_path or _find_model()
        if not os.path.exists(model_path):
            print("[检测器] 未找到模型文件: %s" % model_path)
            return
        try:
            self.model = YoloOnnx(model_path, conf=conf)   # 不用 keep_classes,按名字过滤
            # 按输出通道数自动判定类别数: 输出 [1, 4+nc, anchors]
            try:
                ch = int(self.model.sess.get_outputs()[0].shape[1])
                nc = ch - 4
            except Exception:
                nc = 6
            self.names = CLASS_NAMES_8 if nc == 8 else CLASS_NAMES_6
            print("[检测器] 模型加载成功: %s (nc=%d) onnxruntime" %
                  (os.path.basename(model_path), len(self.names)))
        except Exception as e:
            print("[检测器] 模型加载失败: %s" % e)

    def detect(self, frame):
        """返回 (state_key, annotated_frame)。"""
        if self.model is None:
            return None, frame

        best_key, best_rank = None, 99
        for d in self.model.detect(frame):
            name = self.names.get(d["cls"])
            if not name:
                continue
            x1, y1, x2, y2 = [int(v) for v in d["box"]]
            color = (0, 255, 0) if name == "SafeDriving" else (0, 0, 255)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, "%s %.2f" % (name, d["conf"]),
                        (x1, max(12, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            st = CLASS2STATE.get(name)
            if st is not None:
                rank = SEVERITY.index(st)
                if rank < best_rank:
                    best_rank, best_key = rank, st

        return best_key, frame
