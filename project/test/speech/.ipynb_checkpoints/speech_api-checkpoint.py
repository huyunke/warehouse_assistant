# -*- coding: utf-8 -*-
"""
慧储行者 · 语音播报 API

示例:
    from speech_api import WarehouseSpeaker

    speaker = WarehouseSpeaker()
    speaker.speak("欢迎使用慧储行者")
    speaker.speak_material(info)
"""

import os
import subprocess
import sys
import time
from pathlib import Path

_qr_dir = Path(__file__).resolve().parent.parent / "qr"
if _qr_dir.is_dir() and str(_qr_dir) not in sys.path:
    sys.path.insert(0, str(_qr_dir))

from material_db import make_speech_text
from speech_config import (
    SPEECH_CACHE_DIR,
    TEXT_GUIDE_PREFIX,
    TEXT_LISTEN_EMPTY,
    TEXT_LISTEN_PROMPT,
    TEXT_NOT_FOUND,
    TONGYI_API_KEY,
    TONGYI_TTS_MODEL,
    TONGYI_TTS_VOICE,
    TONGYI_WAV,
    TTS_BACKEND,
)
from speech_listen import listen_once as _listen_once


def _is_mplayer_playing():
    try:
        subprocess.check_output(["pgrep", "-l", "mplayer"])
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def _wait_mplayer_idle():
    while _is_mplayer_playing():
        time.sleep(0.05)


def _play_with_mplayer(audio_path):
    _wait_mplayer_idle()
    os.system(f'mplayer "{audio_path}" < /dev/null > /dev/null 2>&1 &')
    time.sleep(0.5)


def has_tts_config():
    return bool(TONGYI_API_KEY)


def _tts_error_detail(response):
    parts = []
    for name in ("status_code", "code", "message", "request_id"):
        val = getattr(response, name, None)
        if val not in (None, "", 0):
            parts.append(f"{name}={val}")
    return ", ".join(parts) or repr(response)


def _extract_audio_url(response):
    if getattr(response, "output", None) is None:
        raise RuntimeError(f"通义 TTS 失败: {_tts_error_detail(response)}")

    audio = response.output.audio
    if audio is None:
        raise RuntimeError(f"通义 TTS 未返回音频: {_tts_error_detail(response)}")

    url = getattr(audio, "url", None)
    if not url and isinstance(audio, dict):
        url = audio.get("url")
    if not url:
        raise RuntimeError(f"通义 TTS 音频 URL 为空: {_tts_error_detail(response)}")
    return url


def _call_tongyi_tts(text):
    import dashscope

    dashscope.api_key = TONGYI_API_KEY
    model = (TONGYI_TTS_MODEL or "qwen3-tts-flash").strip()

    if model.startswith("qwen3"):
        response = dashscope.MultiModalConversation.call(
            api_key=TONGYI_API_KEY,
            model=model,
            text=text,
            voice=TONGYI_TTS_VOICE,
            language_type="Chinese",
            stream=False,
        )
    else:
        from dashscope.audio.qwen_tts import SpeechSynthesizer

        response = SpeechSynthesizer.call(
            model=model,
            api_key=TONGYI_API_KEY,
            text=text,
            voice=TONGYI_TTS_VOICE,
        )

    return _extract_audio_url(response)


def speak_tongyi(text):
    """通义 TTS + mplayer 播放（树莓派推荐）。"""
    if not TONGYI_API_KEY:
        raise RuntimeError("请在 speech_config.py 配置 TONGYI_API_KEY")

    try:
        import requests
    except ImportError as exc:
        raise ImportError("请安装: pip install requests") from exc

    try:
        import dashscope  # noqa: F401
    except ImportError as exc:
        raise ImportError("请安装: pip install dashscope requests") from exc

    audio_url = _call_tongyi_tts(text)

    SPEECH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    resp = requests.get(audio_url, timeout=30)
    resp.raise_for_status()
    TONGYI_WAV.write_bytes(resp.content)
    _play_with_mplayer(TONGYI_WAV)


class WarehouseSpeaker:
    def __init__(self, backend=None, echo_print=True):
        """
        backend: auto | print | yahboom
        echo_print: 播报时是否打印文字
        """
        self.backend = backend or TTS_BACKEND
        self.echo_print = echo_print

    def speak(self, text):
        text = (text or "").strip()
        if not text:
            return ""

        backend = (self.backend or "auto").lower()
        if self.echo_print:
            print(f"[语音播报] {text}")
            sys.stdout.flush()

        if backend == "print":
            return text

        use_tts = backend in ("yahboom", "auto", "tongyi")
        if use_tts and (backend != "auto" or has_tts_config()):
            try:
                speak_tongyi(text)
                return text
            except Exception as exc:
                print(f"[语音播报] 合成/播放失败，已改为仅打印: {exc}")
                sys.stdout.flush()
                return text

        if backend == "auto" and not has_tts_config():
            print("[语音播报] 未配置 TONGYI_API_KEY，已改为仅打印")
            sys.stdout.flush()
        return text

    def speak_material(self, info):
        return self.speak(make_speech_text(info))

    def speak_not_found(self):
        return self.speak(TEXT_NOT_FOUND)

    def speak_guide(self, info=None, zone=None, location=None):
        if info:
            zone = info.get("zone", "")
            location = info.get("location", "")
        text = f"{TEXT_GUIDE_PREFIX}{zone or ''}{location or ''}。"
        return self.speak(text)

    def on_scan(self, material_id, info, scan_count):
        if info is None:
            self.speak_not_found()
        else:
            self.speak_material(info)

    def listen_once(self, duration_sec=4.0, backend="auto"):
        if self.echo_print:
            print(TEXT_LISTEN_PROMPT)
            sys.stdout.flush()
        text = _listen_once(duration_sec=duration_sec, backend=backend)
        if self.echo_print:
            if text:
                print(f"[语音识别] {text}")
            else:
                print(f"[语音识别] {TEXT_LISTEN_EMPTY}")
            sys.stdout.flush()
        return text


def speak(text, **kwargs):
    return WarehouseSpeaker(**kwargs).speak(text)


def speak_material(info, **kwargs):
    return WarehouseSpeaker(**kwargs).speak_material(info)


def listen_once(**kwargs):
    return WarehouseSpeaker(**kwargs).listen_once()
