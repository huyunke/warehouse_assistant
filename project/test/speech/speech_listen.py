# -*- coding: utf-8 -*-
"""麦克风录音与语音识别（可选）。"""

import sys
import time
import wave
from pathlib import Path

from speech_config import (
    DEFAULT_RECORD_WAV,
    RECORD_CHANNELS,
    RECORD_SAMPLE_RATE,
    SPEECH_CACHE_DIR,
    TONGYI_API_KEY,
    TONGYI_ASR_MODEL,
)


def record_audio(duration_sec=4.0, wav_path=None):
    try:
        import sounddevice as sd
        import numpy as np
    except ImportError as exc:
        raise ImportError("请安装: pip install sounddevice numpy") from exc

    duration_sec = max(0.5, float(duration_sec))
    SPEECH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(wav_path) if wav_path else DEFAULT_RECORD_WAV

    samples = int(duration_sec * RECORD_SAMPLE_RATE)
    audio = sd.rec(samples, samplerate=RECORD_SAMPLE_RATE, channels=RECORD_CHANNELS, dtype="int16")
    sd.wait()

    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(RECORD_CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(RECORD_SAMPLE_RATE)
        wf.writeframes(np.asarray(audio, dtype="int16").tobytes())

    return out


def recognize_wav(wav_path, backend="auto"):
    wav_path = Path(wav_path)
    if not wav_path.exists() or wav_path.stat().st_size == 0:
        return ""

    backend = (backend or "auto").lower()
    if backend == "auto":
        backend = "tongyi" if TONGYI_API_KEY else "input"

    if backend == "tongyi":
        return _recognize_tongyi(wav_path)
    if backend == "input":
        return _recognize_input_fallback()
    raise ValueError(f"未知 ASR 后端: {backend}")


def listen_once(duration_sec=4.0, backend="auto", wav_path=None):
    path = record_audio(duration_sec=duration_sec, wav_path=wav_path)
    return recognize_wav(path, backend=backend)


def _recognize_input_fallback():
    if _in_jupyter():
        print("（未配置 ASR，请在下方输入框输入问题）")
    try:
        return input("你说: ").strip()
    except EOFError:
        return ""


def _recognize_tongyi(wav_path):
    api_key = TONGYI_API_KEY
    if not api_key:
        return _recognize_input_fallback()

    try:
        import dashscope
        from dashscope.audio.asr import Recognition, RecognitionCallback, RecognitionResult
    except ImportError as exc:
        raise ImportError("请安装: pip install dashscope") from exc

    dashscope.api_key = api_key
    model = TONGYI_ASR_MODEL
    result_text = {"value": ""}

    class Callback(RecognitionCallback):
        def on_event(self, result: RecognitionResult) -> None:
            sentence = result.get_sentence()
            if "text" in sentence and RecognitionResult.is_sentence_end(sentence):
                result_text["value"] = sentence["text"]

        def on_error(self, result: RecognitionResult) -> None:
            raise RuntimeError(result.message)

    recognition = Recognition(
        model=model,
        format="wav",
        sample_rate=RECORD_SAMPLE_RATE,
        language_hints=["zh", "en"],
        callback=Callback(),
    )

    recognition.start()
    with open(wav_path, "rb") as f:
        while True:
            chunk = f.read(3200)
            if not chunk:
                break
            recognition.send_audio_frame(chunk)
            time.sleep(0.05)
    recognition.stop()
    return result_text["value"].strip()


def _in_jupyter():
    try:
        from IPython import get_ipython

        return get_ipython().__class__.__name__ == "ZMQInteractiveShell"
    except Exception:
        return False
