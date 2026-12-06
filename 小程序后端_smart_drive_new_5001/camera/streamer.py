#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MJPEG 视频流推流器。用于 Flask 响应和微信小程序实时画面。"""

import cv2
import time
import threading


class VideoStreamer:
    """摄像头采集 + MJPEG 流生成。

    使用方式：
        streamer = VideoStreamer(camera_id=0)
        streamer.start()

        # 在 Flask 中：
        return Response(streamer.generate_mjpeg(),
                        mimetype='multipart/x-mixed-replace; boundary=frame')
    """

    def __init__(self, camera_id=0, width=640, height=480, fps=15):
        self.camera_id = camera_id
        self.width = width
        self.height = height
        self.fps = fps
        self.cap = None
        self.frame = None
        self._lock = threading.Lock()
        self._running = False
        self._thread = None

    def start(self):
        """打开摄像头并启动后台采集线程。"""
        try:
            # 树莓派上默认 GStreamer 后端常打不开 USB 摄像头，优先用 V4L2
            self.cap = cv2.VideoCapture(self.camera_id, cv2.CAP_V4L2)
            if not self.cap.isOpened():
                self.cap.release()
                self.cap = cv2.VideoCapture(self.camera_id)  # 回退默认后端
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)

            if not self.cap.isOpened():
                print("[视频流] 无法打开摄像头 %d" % self.camera_id)
                self.cap = None
                return False

            self._running = True
            self._thread = threading.Thread(target=self._capture_loop, daemon=True)
            self._thread.start()
            print("[视频流] 摄像头 %d 已启动 (%dx%d)" % (self.camera_id, self.width, self.height))
            return True
        except Exception as e:
            print("[视频流] 启动失败: %s" % e)
            return False

    def _capture_loop(self):
        """后台持续采集帧。"""
        while self._running and self.cap is not None:
            ret, frame = self.cap.read()
            if ret:
                with self._lock:
                    self.frame = frame
            else:
                time.sleep(0.01)

    def get_frame(self):
        """获取最新的一帧图像。"""
        with self._lock:
            if self.frame is not None:
                return self.frame.copy()
            return None

    def get_jpeg(self, quality=70):
        """获取最新帧的 JPEG 编码字节。"""
        frame = self.get_frame()
        if frame is None:
            return None
        ret, jpeg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ret:
            return jpeg.tobytes()
        return None

    def generate_mjpeg(self):
        """生成 MJPEG 流的生成器（用于 Flask Response）。

        使用方式：
            return Response(streamer.generate_mjpeg(),
                            mimetype='multipart/x-mixed-replace; boundary=frame')
        """
        while self._running:
            jpeg = self.get_jpeg(quality=60)
            if jpeg is not None:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + jpeg + b'\r\n')
            else:
                time.sleep(0.05)

    @property
    def is_running(self):
        return self._running and self.cap is not None

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
        if self.cap:
            self.cap.release()
