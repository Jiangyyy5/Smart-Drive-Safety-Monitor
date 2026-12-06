#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扬声器驱动 — USB声卡 (C-Media)
   声卡: card 3
   用法: from test_speaker import say, beep
"""

import subprocess, os, struct, time

# USB 声卡设备
DEVICE = "plughw:3,0"
EDGE_TTS = '/home/pi/.local/bin/edge-tts'

# ---- 初始化 ----
cards = os.popen("cat /proc/asound/cards 2>/dev/null").read()
if "USB-Audio" not in cards:
    raise RuntimeError("USB声卡未检测到，请检查是否插入")

# 音量 70%
subprocess.run(['amixer', '-c', '3', 'sset', 'PCM', '70%'],
               capture_output=True, timeout=3)


def say(text, lang='zh'):
    """TTS 播报。lang='zh' 中文女声 / 'en' 英文女声。
       没网时自动降级 espeak。
    """
    voice = 'zh-CN-XiaoxiaoNeural' if lang == 'zh' else 'en-US-JennyNeural'
    tmp = '/tmp/_tts.mp3'

    if os.path.exists(EDGE_TTS):
        # 网络直连微软 TTS 服务器偶发 reset，重试 3 次再降级
        for _ in range(3):
            r = subprocess.run(
                [EDGE_TTS, '--voice', voice, '--text', text, '--write-media', tmp],
                capture_output=True, timeout=30
            )
            if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 0:
                subprocess.run(['mpg123', '-a', DEVICE, '-q', tmp],
                               capture_output=True, timeout=15)
                os.unlink(tmp)
                return
            time.sleep(0.5)

    # 降级: espeak
    tmp_wav = '/tmp/_tts.wav'
    subprocess.run(['espeak', '-v', lang, '-w', tmp_wav, text],
                   capture_output=True, timeout=20)
    subprocess.run(['aplay', '-D', DEVICE, '-q', tmp_wav],
                   capture_output=True, timeout=10)
    os.unlink(tmp_wav)


def beep(freq=800, duration=0.2):
    """短促提示音。beep(1000, 0.5) 更高更长的提示。"""
    rate = 8000
    n = int(rate * duration)
    period = rate / freq
    samples = []
    for i in range(n):
        v = 16000 if (i % int(period)) < (period / 2) else -16000
        samples.append(struct.pack('<h', v))

    data = b''.join(samples)
    data_size = len(data)
    header = struct.pack(
        '<4sI4s4sIHHIIHH4sI',
        b'RIFF', 36 + data_size, b'WAVE',
        b'fmt ', 16, 1, 1, rate,
        rate * 2, 2, 16,
        b'data', data_size
    )

    tmp = '/tmp/_beep.wav'
    with open(tmp, 'wb') as f:
        f.write(header + data)
    subprocess.run(['aplay', '-D', DEVICE, '-q', tmp], capture_output=True, timeout=3)
    os.unlink(tmp)


# ---- 自检（直接运行本文件时执行） ----
if __name__ == '__main__':
    import time
    print("=" * 40)
    print("  扬声器测试  USB Audio (card 3)")
    print("=" * 40)

    print("\n[1] 提示音")
    beep()
    time.sleep(0.3)

    print("[2] 中文播报")
    say('你好，系统已启动')
    time.sleep(0.5)

    print("[3] 英文播报")
    say('System started, temperature normal', 'en')

    print("\n读取成功")
