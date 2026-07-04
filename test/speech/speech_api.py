# -*- coding: utf-8 -*-
"""
慧储行者 · 语音播报 API

示例:
    from speech_api import WarehouseSpeaker

    speaker = WarehouseSpeaker()
    speaker.speak("欢迎使用慧储行者")
    speaker.speak_material(info)
"""

import hashlib
import subprocess
import sys
import threading
import time
from pathlib import Path

_qr_dir = Path(__file__).resolve().parent.parent / "qr"
if _qr_dir.is_dir() and str(_qr_dir) not in sys.path:
    sys.path.insert(0, str(_qr_dir))

from material_db import make_speech_text
from speech_config import (
    ALSA_CARD,
    ALSA_DEVICE,
    AUDIO_PLAYER,
    AUDIO_VOLUME,
    SPEECH_CACHE_DIR,
    TEXT_GUIDE_PREFIX,
    TEXT_NOT_FOUND,
    TONGYI_API_KEY,
    TONGYI_TTS_MODEL,
    TONGYI_TTS_VOICE,
    TONGYI_WAV,
    TTS_BACKEND,
    TTS_CACHE_ENABLE,
)

_cache_lock = threading.Lock()


def _is_mplayer_playing():
    try:
        subprocess.check_output(["pgrep", "-l", "mplayer"])
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def _wait_mplayer_idle():
    while _is_mplayer_playing():
        time.sleep(0.05)


def print_audio_devices():
    """打印声卡列表，没声音时在 Notebook 里先跑这个。"""
    print("=== aplay -l（Playback 设备）===")
    subprocess.run(["aplay", "-l"], check=False)
    print("=== amixer（音量）===")
    subprocess.run(["amixer"], check=False)
    if ALSA_DEVICE:
        print(f"当前 ALSA_DEVICE = {ALSA_DEVICE}")
    else:
        print("当前 ALSA_DEVICE 为空（走系统默认，可能播到 HDMI）")


def _boost_volume():
    """播放前尽量把 USB 声卡音量拉高。"""
    card = str(ALSA_CARD) if ALSA_CARD is not None else None
    targets = ("PCM", "Speaker", "Master", "Playback")
    if card is not None:
        for name in targets:
            subprocess.run(
                ["amixer", "-c", card, "set", name, AUDIO_VOLUME, "unmute"],
                capture_output=True,
                check=False,
            )
    for name in ("PCM", "Master"):
        subprocess.run(
            ["amixer", "set", name, AUDIO_VOLUME, "unmute"],
            capture_output=True,
            check=False,
        )


def _play_mplayer(audio_path):
    cmd = ["mplayer", "-really-quiet"]
    if ALSA_DEVICE:
        cmd.extend(["-ao", f"alsa:device={ALSA_DEVICE}"])
    cmd.append(str(audio_path))
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(f"mplayer 播放失败 (code={result.returncode}): {err}")


def _play_aplay(audio_path):
    cmd = ["aplay"]
    if ALSA_DEVICE:
        cmd.extend(["-D", ALSA_DEVICE])
    cmd.append(str(audio_path))
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(f"aplay 播放失败 (code={result.returncode}): {err}")


def _play_audio(audio_path):
    """阻塞播放，优先 aplay + USB 设备（与终端手动测试一致）。"""
    audio_path = Path(audio_path)
    if not audio_path.is_file():
        raise RuntimeError(f"音频文件不存在: {audio_path}")
    size = audio_path.stat().st_size
    if size == 0:
        raise RuntimeError(f"音频文件为空: {audio_path}")

    _wait_mplayer_idle()
    _boost_volume()

    player = (AUDIO_PLAYER or "auto").lower()
    if player == "aplay":
        order = (("aplay", _play_aplay),)
    elif player == "mplayer":
        order = (("mplayer", _play_mplayer),)
    elif ALSA_DEVICE:
        order = (("aplay", _play_aplay), ("mplayer", _play_mplayer))
    else:
        order = (("mplayer", _play_mplayer), ("aplay", _play_aplay))

    device_label = ALSA_DEVICE or "default"
    print(f"[语音播报] 设备={device_label} 播放器={order[0][0]}")
    sys.stdout.flush()

    errors = []
    for name, func in order:
        try:
            func(audio_path)
            print(f"[语音播报] 播放完成 ({name}, {size} bytes)")
            sys.stdout.flush()
            return
        except FileNotFoundError:
            errors.append(f"{name} 未安装")
        except Exception as exc:
            errors.append(f"{name}: {exc}")

    raise RuntimeError(
        "无法播放音频，请执行: sudo apt install alsa-utils mplayer。"
        + " 详情: " + "; ".join(errors)
    )


def _play_with_mplayer(audio_path):
    _play_audio(audio_path)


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


def _cache_path_for_text(text):
    key = hashlib.sha256(
        f"{TONGYI_TTS_MODEL}|{TONGYI_TTS_VOICE}|{text}".encode("utf-8")
    ).hexdigest()[:20]
    return SPEECH_CACHE_DIR / f"tts_{key}.wav"


def prepare_tts_audio(text):
    """合成或读取缓存音频，返回本地 wav 路径（相同文本不重复下载）。"""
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

    SPEECH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = _cache_path_for_text(text)

    if TTS_CACHE_ENABLE and cache_path.is_file() and cache_path.stat().st_size > 0:
        print(f"[语音播报] 使用缓存 -> {cache_path} ({cache_path.stat().st_size} bytes)")
        sys.stdout.flush()
        return cache_path

    with _cache_lock:
        if TTS_CACHE_ENABLE and cache_path.is_file() and cache_path.stat().st_size > 0:
            print(f"[语音播报] 使用缓存 -> {cache_path} ({cache_path.stat().st_size} bytes)")
            sys.stdout.flush()
            return cache_path

        audio_url = _call_tongyi_tts(text)
        resp = requests.get(audio_url, timeout=30)
        resp.raise_for_status()
        cache_path.write_bytes(resp.content)
        print(f"[语音播报] 音频已下载 -> {cache_path} ({cache_path.stat().st_size} bytes)")
        sys.stdout.flush()

    # 兼容旧路径引用
    try:
        TONGYI_WAV.write_bytes(cache_path.read_bytes())
    except OSError:
        pass

    return cache_path


def speak_tongyi(text):
    """通义 TTS + 本地播放（树莓派推荐）。"""
    audio_path = prepare_tts_audio(text)
    _play_with_mplayer(audio_path)


class WarehouseSpeaker:
    def __init__(self, backend=None, echo_print=True):
        """
        backend: auto | print | yahboom
        echo_print: 播报时是否打印文字
        """
        self.backend = backend or TTS_BACKEND
        self.echo_print = echo_print

    def _speak_tts(self, text):
        path = prepare_tts_audio(text)
        _play_audio(path)

    def speak(self, text, refresh=None, refresh_interval=0.05):
        """
        text: 播报文字
        refresh: 可选回调，播报期间在主线程周期调用（用于刷新 Jupyter 画面）
        """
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
        if not (use_tts and (backend != "auto" or has_tts_config())):
            if backend == "auto" and not has_tts_config():
                print("[语音播报] 未配置 TONGYI_API_KEY，已改为仅打印")
                sys.stdout.flush()
            return text

        try:
            if refresh is not None:
                error = [None]

                def _worker():
                    try:
                        self._speak_tts(text)
                    except Exception as exc:
                        error[0] = exc

                thread = threading.Thread(target=_worker, daemon=True)
                thread.start()
                while thread.is_alive():
                    try:
                        refresh()
                    except Exception:
                        pass
                    time.sleep(refresh_interval)
                thread.join()
                if error[0]:
                    raise error[0]
            else:
                self._speak_tts(text)
            return text
        except Exception as exc:
            print(f"[语音播报] 合成/播放失败，已改为仅打印: {exc}")
            sys.stdout.flush()
            return text

    def speak_material(self, info, refresh=None, refresh_interval=0.05):
        return self.speak(make_speech_text(info), refresh=refresh, refresh_interval=refresh_interval)

    def speak_not_found(self, refresh=None, refresh_interval=0.05):
        return self.speak(TEXT_NOT_FOUND, refresh=refresh, refresh_interval=refresh_interval)

    def speak_guide(self, info=None, zone=None, location=None, refresh=None, refresh_interval=0.05):
        if info:
            zone = info.get("zone", "")
            location = info.get("location", "")
        text = f"{TEXT_GUIDE_PREFIX}{zone or ''}{location or ''}。"
        return self.speak(text, refresh=refresh, refresh_interval=refresh_interval)

    def on_scan(self, material_id, info, scan_count):
        if info is None:
            self.speak_not_found()
        else:
            self.speak_material(info)


def speak(text, **kwargs):
    return WarehouseSpeaker(**kwargs).speak(text)


def speak_material(info, **kwargs):
    return WarehouseSpeaker(**kwargs).speak_material(info)
