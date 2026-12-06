#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""USB 扬声器驱动：播放音频文件或合成告警音。

   使用方式：
       spk = Speaker()
       spk.beep()              # 短促提示音
       spk.alarm('fast')       # 急促报警
       spk.alarm('slow')       # 缓慢报警
       spk.alarm('medium')     # 间歇报警
       spk.say(text)           # TTS 语音播报（edge-tts 女声）
       spk.play_file('/path/to/file.wav')  # 播放指定文件
"""

import subprocess
import threading
import time
import os
import shutil

# USB 声卡 + edge-tts（统一为微软女声）
DEVICE = "plughw:3,0"


class Speaker:
    """USB 扬声器：通过系统音频接口播放声音。"""

    def __init__(self, volume=80):
        self.volume = volume       # 0-100
        self._alarming = False
        self._thread = None
        self._set_volume(volume)

    def _set_volume(self, vol):
        """设置系统音量 (amixer)。"""
        try:
            subprocess.run(
                ['amixer', 'sset', 'Master', f'{vol}%'],
                capture_output=True, timeout=2
            )
        except Exception:
            pass  # 音量设置不影响核心功能

    def _run_cmd(self, cmd, timeout=10):
        """执行系统命令。"""
        try:
            subprocess.run(cmd, shell=True, capture_output=True,
                           timeout=timeout, check=False)
        except Exception:
            pass

    # ---- 合成音（无外部文件依赖） ----

    def beep(self, duration=0.15, freq=800):
        """短促提示音（使用 speaker-test 生成单频音）。"""
        # 用 sox 或 speaker-test 生成短音
        # 方式A: sox
        if shutil_which('sox'):
            self._run_cmd(
                f'sox -n -t alsa default synth {duration} sin {freq} vol 0.3',
                timeout=3
            )
        # 方式B: 用 Python 内置方法写 WAV 再播放
        else:
            self._play_tone(freq, duration)

    def _play_tone(self, freq, duration):
        """用 Python 生成方波 WAV 并通过 aplay 播放。"""
        import math
        import struct
        import tempfile

        sample_rate = 8000
        amplitude = 16000
        n_samples = int(sample_rate * duration)

        # 生成方波样本
        samples = []
        period = sample_rate / freq
        for i in range(n_samples):
            val = amplitude if (i % int(period)) < (period / 2) else -amplitude
            samples.append(val)

        # 写临时 WAV 文件
        data = struct.pack('<' + 'h' * n_samples, *samples)
        try:
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
                tmp_path = f.name
                # 手动构造最小 WAV 头 + 数据
                data_size = len(data)
                riff_size = 36 + data_size
                header = struct.pack(
                    '<4sI4s4sIHHIIHH4sI',
                    b'RIFF', riff_size, b'WAVE',
                    b'fmt ', 16, 1, 1, sample_rate,
                    sample_rate * 2, 2, 16,
                    b'data', data_size
                )
                f.write(header + data)

            self._run_cmd(f'aplay -q {tmp_path}', timeout=3)
            os.unlink(tmp_path)
        except Exception:
            pass

    def play_file(self, path):
        """播放指定音频文件。"""
        if not os.path.exists(path):
            print(f"[Speaker] 文件不存在: {path}")
            return False
        self._run_cmd(f'aplay -q {path}', timeout=30)
        return True

    # ---- 报警模式 ----

    def alarm(self, mode='fast'):
        """非阻塞启动报警。mode: 'fast' | 'slow' | 'medium' | 'off'"""
        if mode == 'off':
            self.stop()
            return
        if self._alarming and hasattr(self, '_alarm_mode') and self._alarm_mode == mode:
            return
        if self._alarming:
            self.stop()

        self._alarm_mode = mode
        self._alarming = True
        self._thread = threading.Thread(target=self._alarm_loop, daemon=True)
        self._thread.start()

    def _alarm_loop(self):
        """后台报警循环。"""
        # 频率映射
        freqs = {'fast': 1000, 'slow': 600, 'medium': 800}
        # 节拍映射 (on, off, repeat)
        patterns = {
            'fast':   [(0.08, 0.08)],                         # 急促高频
            'slow':   [(0.3, 0.3)],                           # 缓慢
            'medium': [(0.1, 0.2), (0.1, 0.2), (0, 0.4)],     # 间歇
        }

        freq = freqs.get(self._alarm_mode, 800)
        pattern = patterns.get(self._alarm_mode, [(0.08, 0.08)])
        idx = 0

        while self._alarming:
            on_time, off_time = pattern[idx % len(pattern)]
            idx += 1
            if on_time > 0:
                self._play_tone(freq, on_time)
            if off_time > 0:
                time.sleep(off_time)

    def stop(self):
        """停止报警。"""
        self._alarming = False
        t = self._thread
        if t is not None and t.is_alive():
            t.join(timeout=0.5)
        self._thread = None

    # ---- TTS 语音 ----

    def say(self, text, lang='zh'):
        """TTS 语音播报（edge-tts 微软女声，没网时降级 espeak）。"""
        # 1) edge-tts 优先（统一女声，网络偶发 reset 时重试 3 次）
        edge = shutil.which('edge-tts') or '/home/pi/.local/bin/edge-tts'
        if os.path.exists(edge):
            voice = 'zh-CN-XiaoxiaoNeural' if lang == 'zh' else 'en-US-JennyNeural'
            tmp = '/tmp/_tts.mp3'
            for _ in range(3):
                try:
                    r = subprocess.run(
                        [edge, '--voice', voice, '--text', text, '--write-media', tmp],
                        capture_output=True, timeout=30
                    )
                    if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 0:
                        subprocess.run(['mpg123', '-a', DEVICE, '-q', tmp],
                                       capture_output=True, timeout=15)
                        os.unlink(tmp)
                        return
                except Exception:
                    pass
                time.sleep(0.5)

        # 2) 降级: espeak
        if shutil.which('espeak'):
            self._run_cmd(f'espeak -v {lang} "{text}" 2>/dev/null', timeout=20)
        elif shutil.which('espeak-ng'):
            self._run_cmd(f'espeak-ng -v {lang} "{text}" 2>/dev/null', timeout=20)
        else:
            print(f"[Speaker] TTS 不可用（请 apt install espeak），文本: {text}")
