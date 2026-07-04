# -*- coding: utf-8 -*-
"""语音识别模块配置（直接在此修改）。"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LISTEN_CACHE_DIR = BASE_DIR / ".listen_cache"
DEFAULT_RECORD_WAV = LISTEN_CACHE_DIR / "recorded.wav"

# 百炼 / 通义 API Key（ASR 用，可与 speech_config 保持一致）
TONGYI_API_KEY = "sk-ws-H.RXEXIPY.77D1.MEYCIQCT_ZFHQd-_mWhksNve4oIGWuesDOsgPQxLnZ1NDBD8JgIhAMZJ4d197R2fPcwFJnUFqrWGDvCGEUBCBrGZN2rW3AYi"
TONGYI_ASR_MODEL = "paraformer-realtime-v2"

# ASR 要求 16kHz；USB 麦克风常见只支持 44100/48000，录音后会自动重采样
ASR_SAMPLE_RATE = 16000
RECORD_SAMPLE_RATE = 16000
RECORD_SAMPLE_RATE_CANDIDATES = (48000, 44100, 32000, 16000, 8000)
RECORD_CHANNELS = 1
# sounddevice 输入设备号，None=系统默认；可用 sd.query_devices() 查看
RECORD_DEVICE = None

# fixed=固定时长录音 | vad=检测到说话再录（嘈杂环境推荐）
RECORD_MODE = "vad"
RECORD_FIXED_SEC = 4.0

# VAD：先测环境噪声，再等人声；说完静音后自动结束
VAD_CALIBRATION_SEC = 0.6
VAD_MAX_WAIT_SEC = 15.0
VAD_MAX_RECORD_SEC = 10.0
VAD_CHUNK_MS = 100
VAD_SILENCE_CHUNKS = 14
# 人声需高于环境噪声的倍数；人离得远时可适当调小（如 1.8~2.2）
VAD_START_RATIO = 2.0
VAD_END_RATIO = 1.35
# 绝对音量下限；远距离拾音偏小，适当降低（如 350~500）
VAD_MIN_START = 400
VAD_MIN_END = 220
# 开始阈值上限，避免播报余音把阈值抬太高
VAD_MAX_START = 7000
# 未检测到人声时，是否用更低阈值自动重试一次
VAD_RETRY_SENSITIVE = True
VAD_RETRY_SENSITIVITY = 0.6
# 停止播报后等待喇叭余音消失，再开始 VAD 校准（秒）
VAD_SETTLE_SEC = 1.0
# 录音后基础数字增益（人声仍偏小可调到 3.5~5.0）
RECORD_GAIN = 3.5
# 自适应增益：按实际音量拉到目标响度，远距离人声更有效
RECORD_AGC_ENABLE = True
RECORD_AGC_TARGET_RMS = 5500
RECORD_AGC_MAX_GAIN = 12.0
RECORD_AGC_MIN_RMS = 60
# 采集音量（USB 声卡卡号，与 aplay -l 一致；None 则跳过）
ALSA_CAPTURE_CARD = 2
ALSA_CAPTURE_VOLUME = "150%"

TEXT_LISTEN_PROMPT = "请说话…"
TEXT_LISTEN_EMPTY = "没有听清，请再大声说一次或靠近一些。"
