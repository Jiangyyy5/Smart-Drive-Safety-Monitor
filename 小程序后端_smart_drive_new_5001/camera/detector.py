#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""YOLO 驾驶员状态检测器，从 final.py 抽离并增强。"""

import cv2
import os

try:
    from ultralytics import YOLO
    HAS_YOLO = True
except ImportError:
    HAS_YOLO = False

from config import MODEL_PATH, CONF_THRESHOLD, CLASS_MAP


class Detector:
    """YOLO 驾驶员状态检测器。

    使用方式：
        detector = Detector()
        state_key, frame = detector.detect(frame)  # 返回状态键和带标注的帧
    """

    def __init__(self, model_path=MODEL_PATH, conf=CONF_THRESHOLD):
        self.model = None
        self.conf = conf
        self.names = {}

        if not HAS_YOLO:
            print("[检测器] 未安装 ultralytics，检测功能不可用")
            return

        if not os.path.exists(model_path):
            print("[检测器] 未找到模型文件: %s" % model_path)
            return

        try:
            self.model = YOLO(model_path)
            self.names = self.model.names
            print("[检测器] 模型加载成功，类别: %s" % self.names)
        except Exception as e:
            print("[检测器] 模型加载失败: %s" % e)

    def detect(self, frame):
        """对单帧运行 YOLO 检测。

        返回: (state_key, annotated_frame)
          state_key: 'neutral'|'distraction'|'cellphone'|'microsleep'|None
          annotated_frame: 画了检测框的帧
        """
        if self.model is None:
            return None, frame

        results = self.model(frame, conf=self.conf, verbose=False)
        best_conf = 0.0
        best_key = None

        for box in results[0].boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            x1, y1, x2, y2 = [int(v) for v in box.xyxy[0]]
            cls_name = self.names[cls_id].lower()
            state_key = CLASS_MAP.get(cls_name)

            # 画绿色检测框
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)

            if state_key is not None and conf > best_conf:
                best_conf = conf
                best_key = state_key

        return best_key, frame
