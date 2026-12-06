
import subprocess, os
EDGE = "/home/pi/.local/bin/edge-tts"
tmp = "/tmp/_dbg.mp3"
text = "检测到疲劳驾驶，请立即靠边休息"

print("edge-tts 脚本存在:", os.path.exists(EDGE))

# 直接用 python3 -m edge_tts 更稳（root已装系统级）
r = subprocess.run(
    ["python3", "-m", "edge_tts", "--voice", "zh-CN-XiaoxiaoNeural",
     "--text", text, "--write-media", tmp],
    capture_output=True, timeout=30
)
print("生成 returncode:", r.returncode)
print("stderr:", r.stderr.decode()[:200])
print("文件大小:", os.path.getsize(tmp) if os.path.exists(tmp) else "无")

if os.path.exists(tmp) and os.path.getsize(tmp) > 0:
    r2 = subprocess.run(["mpg123", "-a", "plughw:3,0", "-q", tmp], capture_output=True, timeout=15)
    print("播放 returncode:", r2.returncode)
    print("播放 stderr:", r2.stderr.decode()[:200])
    os.unlink(tmp)
print("DONE")
