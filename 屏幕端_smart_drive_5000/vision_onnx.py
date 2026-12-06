#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vision_onnx.py — 用 onnxruntime 跑 YOLOv8（多类别），不依赖 torch/ultralytics。

用法：
    from vision_onnx import YoloOnnx
    det = YoloOnnx("yolov8n.onnx", imgsz=320)
    dets = det.detect(frame)     # [{'cls':0,'name':'person','conf':.9,'box':[x1,y1,x2,y2]}, ...]

    # 只关心某些类别（person=0, cell phone=67）：
    det = YoloOnnx("yolov8n.onnx", keep_classes={0, 67})

单独测试（接了 USB 摄像头，桌面环境）：
    python3 vision_onnx.py
"""

import cv2
import numpy as np
import onnxruntime as ort

# COCO 80 类名称（YOLOv8 默认）
COCO_NAMES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train",
    "truck", "boat", "traffic light", "fire hydrant", "stop sign",
    "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag",
    "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball", "kite",
    "baseball bat", "baseball glove", "skateboard", "surfboard",
    "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon",
    "bowl", "banana", "apple", "sandwich", "orange", "broccoli", "carrot",
    "hot dog", "pizza", "donut", "cake", "chair", "couch", "potted plant",
    "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote",
    "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush",
]


class YoloOnnx:
    def __init__(self, model_path, conf=0.40, iou=0.45, imgsz=640,
                 keep_classes=None):
        # keep_classes=None 表示保留所有类别；否则传一个集合，如 {0, 67}
        so = ort.SessionOptions()
        so.intra_op_num_threads = 4        # Pi4 四核
        self.sess = ort.InferenceSession(
            model_path, sess_options=so, providers=["CPUExecutionProvider"])
        inp0 = self.sess.get_inputs()[0]
        self.inp = inp0.name
        # 自动读取模型输入尺寸（固定尺寸时以模型为准，避免尺寸不匹配报错）
        ih, iw = inp0.shape[2], inp0.shape[3]
        self.imgsz = ih if isinstance(ih, int) else imgsz
        self.conf, self.iou = conf, iou
        self.keep = keep_classes
        print(f"[YoloOnnx] 模型输入尺寸 imgsz={self.imgsz}")

    def _letterbox(self, img):
        h, w = img.shape[:2]
        r = min(self.imgsz / h, self.imgsz / w)
        nh, nw = int(round(h * r)), int(round(w * r))
        resized = cv2.resize(img, (nw, nh))
        canvas = np.full((self.imgsz, self.imgsz, 3), 114, dtype=np.uint8)
        top, left = (self.imgsz - nh) // 2, (self.imgsz - nw) // 2
        canvas[top:top + nh, left:left + nw] = resized
        return canvas, r, left, top

    def detect(self, frame):
        img, r, dw, dh = self._letterbox(frame)
        blob = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        blob = np.ascontiguousarray(blob)

        out = self.sess.run(None, {self.inp: blob})[0]   # [1, 84, 8400]
        out = np.squeeze(out).T                           # [8400, 84]

        boxes_xywh = out[:, :4]
        cls_scores = out[:, 4:]
        cls_ids = cls_scores.argmax(1)
        confs = cls_scores.max(1)

        keep = confs > self.conf
        if self.keep is not None:
            keep &= np.isin(cls_ids, list(self.keep))
        boxes_xywh, confs, cls_ids = boxes_xywh[keep], confs[keep], cls_ids[keep]
        if len(boxes_xywh) == 0:
            return []

        cx, cy, bw, bh = boxes_xywh.T
        x1 = (cx - bw / 2 - dw) / r
        y1 = (cy - bh / 2 - dh) / r
        x2 = (cx + bw / 2 - dw) / r
        y2 = (cy + bh / 2 - dh) / r

        boxes_for_nms = np.stack([x1, y1, x2 - x1, y2 - y1], axis=1).tolist()
        idxs = cv2.dnn.NMSBoxes(boxes_for_nms, confs.tolist(), self.conf, self.iou)
        if len(idxs) == 0:
            return []
        idxs = np.array(idxs).flatten()

        res = []
        for i in idxs:
            ci = int(cls_ids[i])
            res.append({
                "cls": ci,
                "name": COCO_NAMES[ci] if ci < len(COCO_NAMES) else str(ci),
                "conf": float(confs[i]),
                "box": [float(x1[i]), float(y1[i]), float(x2[i]), float(y2[i])],
            })
        return res


# ── 单独测试 ──
if __name__ == "__main__":
    # 只检测 person(0) 和 cell phone(67)
    det = YoloOnnx("yolov8n.onnx", imgsz=320, keep_classes={0, 67})
    cap = cv2.VideoCapture(0)
    print("按 q 退出")
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        for d in det.detect(frame):
            x1, y1, x2, y2 = map(int, d["box"])
            color = (0, 0, 255) if d["name"] == "cell phone" else (0, 255, 0)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, f'{d["name"]} {d["conf"]:.2f}', (x1, y1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        cv2.imshow("test", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
    cap.release()
    cv2.destroyAllWindows()
