# -*- coding: utf-8 -*-
"""语音模块配置（直接在此修改）。"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SPEECH_CACHE_DIR = BASE_DIR / ".speech_cache"
DEFAULT_RECORD_WAV = SPEECH_CACHE_DIR / "recorded.wav"
TONGYI_WAV = SPEECH_CACHE_DIR / "yahboom_answer.wav"

# auto | print | yahboom
TTS_BACKEND = "yahboom"

# 百炼 / 通义 API Key（在此填写）
TONGYI_API_KEY = "sk-266ddb27225b4fc6aa8cc5efe0d66217"
TONGYI_TTS_MODEL = "qwen3-tts-flash"
TONGYI_TTS_VOICE = "Cherry"
TONGYI_ASR_MODEL = "paraformer-realtime-v2"

# 树莓派音频输出（aplay -l 查看卡号）
# Card 0/1=HDMI，Card 2=USB 喇叭（Yahboom 常见）→ 用 plughw:2,0
ALSA_DEVICE = "plughw:2,0"
# 播放方式：终端 aplay 有声音时用 aplay；mplayer | aplay | auto
AUDIO_PLAYER = "aplay"
# 播放前把 USB 声卡音量拉到最大（对应 ALSA_DEVICE 里的卡号 2）
ALSA_CARD = 2
AUDIO_VOLUME = "80%"

RECORD_SAMPLE_RATE = 16000
RECORD_CHANNELS = 1

TEXT_NOT_FOUND = "库中未找到该物料，请联系仓管登记。"
TEXT_GUIDE_PREFIX = "请跟我来，目标货位"
TEXT_LISTEN_PROMPT = "请开始说话…"
TEXT_LISTEN_EMPTY = "没有听清，请再说一次。"
TTS_CACHE_ENABLE = True