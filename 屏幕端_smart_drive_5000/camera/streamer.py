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
        self.annotated = None          # 检测线程写入的带框帧
        self._anno_ts = 0.0
        self._lock = threading.Lock()
        self._running = False
        self._thread = None

    def _open_index(self, idx):
        """尝试打开某个索引,设 MJPG+分辨率,并真正读一帧确认是采集节点。"""
        cap = cv2.VideoCapture(idx, cv2.CAP_V4L2)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(idx)          # 回退默认后端
        if cap.isOpened():
            # 关键:isOpened() 对元数据节点也会返回 True,必须真正 read 一帧确认
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            cap.set(cv2.CAP_PROP_FPS, self.fps)
            ok, _ = cap.read()
            if ok:
                return cap
        cap.release()
        return None

    def start(self):
        """自动探测可用摄像头(先试指定索引,再试 1/0/2/3)并启动采集线程。"""
        try:
            # UVC 相机常有多个 video 节点,采集节点不一定是 0;逐个试+读帧确认
            order = [self.camera_id] + [i for i in (1, 0, 2, 3) if i != self.camera_id]
            self.cap = None
            for idx in order:
                cap = self._open_index(idx)
                if cap is not None:
                    self.cap = cap
                    self.camera_id = idx
                    break
                print("[视频流] 索引 %d 不是可用采集设备,尝试下一个" % idx)

            if self.cap is None:
                print("[视频流] 未找到可用摄像头 (试过 %s)" % order)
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
        """获取最新的原始帧(供检测线程输入)。"""
        with self._lock:
            if self.frame is not None:
                return self.frame.copy()
            return None

    def set_annotated(self, frame):
        """检测线程把画好框的帧写回,供 MJPEG 显示。"""
        if frame is None:
            return
        with self._lock:
            self.annotated = frame
            self._anno_ts = time.time()

    def _display_frame(self):
        """优先返回新鲜的带框帧,否则回退原始帧。"""
        with self._lock:
            if self.annotated is not None and (time.time() - self._anno_ts) < 1.5:
                return self.annotated.copy()
            if self.frame is not None:
                return self.frame.copy()
            return None

    def get_jpeg(self, quality=70):
        """获取用于显示的 JPEG(带框优先)。"""
        frame = self._display_frame()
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
