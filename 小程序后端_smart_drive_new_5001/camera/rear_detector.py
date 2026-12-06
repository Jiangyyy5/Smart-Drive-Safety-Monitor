#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""后座摄像头人员检测（儿童滞留监测用）。

使用 OpenCV + HOG 行人检测或 Haar Cascade 检测后座是否有人员。
如果没有后座专用摄像头，可以复用驾驶员摄像头（停车时转向后座）。
"""

import cv2
import os


class RearSeatDetector:
    """后座人员检测器。

    使用 HOG + SVM 行人检测（OpenCV 内置，无需额外模型）。
    注意：HOG 检测器对坐姿人体检测精度有限，建议后续替换为专用模型。
    """

    def __init__(self):
        # 初始化 HOG 行人检测器
        self.hog = cv2.HOGDescriptor()
        self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        self.person_detected = False
        self.detection_count = 0  # 连续检测到人的帧数
        self.CONSECUTIVE_THRESHOLD = 5  # 连续5帧检测到人才确认

    def detect(self, frame):
        """检测帧中是否有人员。

        返回: (has_person, annotated_frame)
        """
        if frame is None:
            return False, None

        # 缩小帧以加速检测
        h, w = frame.shape[:2]
        small = cv2.resize(frame, (w // 2, h // 2))

        # HOG 行人检测
        boxes, weights = self.hog.detectMultiScale(
            small,
            winStride=(8, 8),
            padding=(8, 8),
            scale=1.05,
            hitThreshold=0.3  # 降低阈值提高召回率
        )

        # 坐标还原
        for box in boxes:
            x, y, bw, bh = [v * 2 for v in box]
            cv2.rectangle(frame, (x, y), (x + bw, y + bh), (0, 0, 255), 2)
            cv2.putText(frame, 'Person', (x, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

        has_person = len(boxes) > 0

        # 连续帧检测防抖
        if has_person:
            self.detection_count += 1
        else:
            self.detection_count = max(0, self.detection_count - 1)

        self.person_detected = self.detection_count >= self.CONSECUTIVE_THRESHOLD

        return self.person_detected, frame
