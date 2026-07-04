# -*- coding: utf-8 -*-
"""麦克风录音与语音识别。"""

import subprocess
import sys
import time
import wave
from pathlib import Path

from listen_config import (
    ALSA_CAPTURE_CARD,
    ALSA_CAPTURE_VOLUME,
    ASR_SAMPLE_RATE,
    DEFAULT_RECORD_WAV,
    LISTEN_CACHE_DIR,
    RECORD_AGC_ENABLE,
    RECORD_AGC_MAX_GAIN,
    RECORD_AGC_MIN_RMS,
    RECORD_AGC_TARGET_RMS,
    RECORD_CHANNELS,
    RECORD_DEVICE,
    RECORD_FIXED_SEC,
    RECORD_GAIN,
    RECORD_MODE,
    RECORD_SAMPLE_RATE,
    RECORD_SAMPLE_RATE_CANDIDATES,
    TEXT_LISTEN_EMPTY,
    TEXT_LISTEN_PROMPT,
    TONGYI_API_KEY,
    TONGYI_ASR_MODEL,
    VAD_CALIBRATION_SEC,
    VAD_CHUNK_MS,
    VAD_END_RATIO,
    VAD_MAX_RECORD_SEC,
    VAD_MAX_WAIT_SEC,
    VAD_MIN_END,
    VAD_MIN_START,
    VAD_MAX_START,
    VAD_RETRY_SENSITIVE,
    VAD_RETRY_SENSITIVITY,
    VAD_SETTLE_SEC,
    VAD_SILENCE_CHUNKS,
    VAD_START_RATIO,
)

_resolved_record = {"device": None, "sample_rate": None}


def print_input_devices():
    """打印可用输入设备，录音失败时在 Notebook 里先跑这个。"""
    import sounddevice as sd

    print(sd.query_devices())
    print(f"默认输入设备: {sd.default.device[0]}")


def boost_capture_volume():
    """尽量拉高 USB 麦克风采集音量。"""
    card = ALSA_CAPTURE_CARD
    if card is None:
        return
    for name in (
        "Capture",
        "Mic",
        "Microphone",
        "PCM",
        "Digital",
        "Mic Boost",
        "Capture Boost",
        "Input Gain",
    ):
        subprocess.run(
            ["amixer", "-c", str(card), "set", name, ALSA_CAPTURE_VOLUME, "cap"],
            capture_output=True,
            check=False,
        )


def _chunk_rms(chunk_bytes):
    import numpy as np

    data = np.frombuffer(chunk_bytes, dtype=np.int16)
    if data.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(data.astype(np.float64) ** 2)))


def _resample_int16(data, orig_sr, target_sr):
    import numpy as np

    if orig_sr == target_sr:
        return np.asarray(data, dtype="int16").reshape(-1)
    data = np.asarray(data, dtype=np.float64).reshape(-1)
    n = max(1, int(len(data) * target_sr / orig_sr))
    x_old = np.linspace(0.0, 1.0, num=len(data), endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=n, endpoint=False)
    return np.interp(x_new, x_old, data).astype(np.int16)


def _apply_gain(audio, gain):
    import numpy as np

    if not gain or gain == 1.0:
        return np.asarray(audio, dtype="int16").reshape(-1)
    boosted = np.clip(np.asarray(audio, dtype=np.float64) * gain, -32768, 32767)
    return boosted.astype(np.int16)


def _audio_rms(audio):
    import numpy as np

    data = np.asarray(audio, dtype=np.float64).reshape(-1)
    if data.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(data ** 2)))


def _enhance_audio_for_asr(audio):
    """基础增益 + 自适应增益，提升远距离/小声语音识别率。"""
    import numpy as np

    audio = _apply_gain(audio, RECORD_GAIN)
    if not RECORD_AGC_ENABLE:
        return audio

    rms = _audio_rms(audio)
    if rms < RECORD_AGC_MIN_RMS:
        return audio

    agc_gain = min(RECORD_AGC_MAX_GAIN, RECORD_AGC_TARGET_RMS / rms)
    if agc_gain <= 1.05:
        return audio

    boosted = np.clip(np.asarray(audio, dtype=np.float64) * agc_gain, -32768, 32767)
    print(
        f"[录音] 自适应增益 x{agc_gain:.2f} "
        f"(原始RMS={rms:.0f} -> 目标≈{RECORD_AGC_TARGET_RMS})"
    )
    sys.stdout.flush()
    return boosted.astype(np.int16)


def _write_wav(out, audio, sample_rate):
    import numpy as np

    audio = np.asarray(audio, dtype="int16").reshape(-1)
    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(RECORD_CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio.tobytes())


def _resolve_record_settings(sd):
    global _resolved_record
    if _resolved_record["sample_rate"] is not None:
        return _resolved_record["device"], _resolved_record["sample_rate"]

    device = RECORD_DEVICE
    candidates = [RECORD_SAMPLE_RATE]
    for rate in RECORD_SAMPLE_RATE_CANDIDATES:
        if rate not in candidates:
            candidates.append(rate)

    if device is None:
        try:
            default_input = sd.default.device[0]
            if default_input is not None and int(default_input) >= 0:
                info = sd.query_devices(default_input, "input")
                default_sr = int(info["default_samplerate"])
                candidates = [default_sr] + [r for r in candidates if r != default_sr]
        except Exception:
            pass

    errors = []
    for rate in candidates:
        try:
            sd.check_input_settings(device=device, channels=RECORD_CHANNELS, samplerate=rate)
            _resolved_record = {"device": device, "sample_rate": rate}
            print(f"[录音] 使用设备={device}, 采样率={rate}Hz -> ASR {ASR_SAMPLE_RATE}Hz")
            sys.stdout.flush()
            return device, rate
        except Exception as exc:
            errors.append(f"{rate}Hz: {exc}")

    raise RuntimeError(
        "无法打开麦克风，请检查 USB 麦克风连接。"
        f" 尝试过的采样率: {', '.join(str(r) for r in candidates)}。"
        " 可在 listen_config.py 设置 RECORD_DEVICE，或运行 print_input_devices() 查看设备。"
        f" 详情: {' | '.join(errors[:3])}"
    )


def _read_chunk(stream, chunk_samples):
    import numpy as np

    data, _overflowed = stream.read(chunk_samples)
    return np.asarray(data, dtype="int16").reshape(-1).tobytes()


def _measure_ambient_rms(stream, chunk_samples, seconds):
    total = 0.0
    count = 0
    deadline = time.time() + max(0.2, float(seconds))
    while time.time() < deadline:
        total += _chunk_rms(_read_chunk(stream, chunk_samples))
        count += 1
    return total / max(count, 1)


def _record_audio_vad(
    wav_path,
    max_wait_sec=None,
    max_record_sec=None,
    settle_sec=None,
    sensitivity=1.0,
):
    import numpy as np
    import sounddevice as sd

    boost_capture_volume()
    settle_sec = VAD_SETTLE_SEC if settle_sec is None else float(settle_sec)
    if settle_sec > 0:
        time.sleep(settle_sec)

    LISTEN_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(wav_path) if wav_path else DEFAULT_RECORD_WAV

    device, capture_rate = _resolve_record_settings(sd)
    chunk_samples = max(1, int(capture_rate * VAD_CHUNK_MS / 1000))
    max_wait_sec = float(max_wait_sec if max_wait_sec is not None else VAD_MAX_WAIT_SEC)
    max_record_sec = float(max_record_sec if max_record_sec is not None else VAD_MAX_RECORD_SEC)

    frames = []
    sens = max(0.35, min(1.0, float(sensitivity)))
    pre_roll = max(4, int(0.6 / (VAD_CHUNK_MS / 1000)))
    pre_buffer = []

    with sd.InputStream(
        samplerate=capture_rate,
        channels=RECORD_CHANNELS,
        dtype="int16",
        device=device,
        blocksize=chunk_samples,
    ) as stream:
        ambient = _measure_ambient_rms(stream, chunk_samples, VAD_CALIBRATION_SEC)
        start_threshold = max(VAD_MIN_START * sens, ambient * VAD_START_RATIO * sens)
        start_threshold = min(start_threshold, VAD_MAX_START)
        end_threshold = max(
            VAD_MIN_END * sens,
            min(ambient * VAD_END_RATIO * sens, VAD_MAX_START * 0.7),
        )
        retry_hint = "（灵敏重试）" if sens < 0.99 else ""
        print(
            f"[VAD] 环境音量={ambient:.0f}, 开始阈值={start_threshold:.0f}, "
            f"结束阈值={end_threshold:.0f}{retry_hint}"
        )
        sys.stdout.flush()

        wait_deadline = time.time() + max_wait_sec
        recording = False
        record_start = None
        silence_count = 0

        while True:
            chunk = _read_chunk(stream, chunk_samples)
            vol = _chunk_rms(chunk)

            if not recording:
                pre_buffer.append(chunk)
                if len(pre_buffer) > pre_roll:
                    pre_buffer.pop(0)
                if vol >= start_threshold:
                    recording = True
                    record_start = time.time()
                    frames.extend(pre_buffer)
                    frames.append(chunk)
                    silence_count = 0
                    print("[VAD] 检测到人声，开始录音")
                    sys.stdout.flush()
                elif time.time() >= wait_deadline:
                    print("[VAD] 等待超时，未检测到人声")
                    sys.stdout.flush()
                    break
                continue

            frames.append(chunk)
            if vol < end_threshold:
                silence_count += 1
            else:
                silence_count = 0

            if silence_count >= VAD_SILENCE_CHUNKS:
                print("[VAD] 检测到静音，结束录音")
                sys.stdout.flush()
                break
            if time.time() - record_start >= max_record_sec:
                print("[VAD] 达到最长录音时间")
                sys.stdout.flush()
                break

    if not frames:
        print("[VAD] 未录到有效人声，跳过 ASR")
        sys.stdout.flush()
        return None

    audio = np.frombuffer(b"".join(frames), dtype="int16")
    audio = _enhance_audio_for_asr(audio)
    if capture_rate != ASR_SAMPLE_RATE:
        audio = _resample_int16(audio, capture_rate, ASR_SAMPLE_RATE)
    _write_wav(out, audio, ASR_SAMPLE_RATE)
    print(f"[VAD] 已保存 {len(audio) / ASR_SAMPLE_RATE:.1f}s 音频")
    sys.stdout.flush()
    return out


def record_audio(duration_sec=None, wav_path=None, mode=None, settle_sec=None):
    try:
        import sounddevice as sd
        import numpy as np
    except ImportError as exc:
        raise ImportError("请安装: pip install sounddevice numpy") from exc

    mode = (mode or RECORD_MODE or "fixed").lower()
    if mode == "vad":
        path = _record_audio_vad(
            wav_path=wav_path,
            max_wait_sec=VAD_MAX_WAIT_SEC,
            max_record_sec=duration_sec or VAD_MAX_RECORD_SEC,
            settle_sec=settle_sec,
        )
        if path is None and VAD_RETRY_SENSITIVE:
            print("[VAD] 未检测到人声，降低阈值重试一次…")
            sys.stdout.flush()
            path = _record_audio_vad(
                wav_path=wav_path,
                max_wait_sec=VAD_MAX_WAIT_SEC,
                max_record_sec=duration_sec or VAD_MAX_RECORD_SEC,
                settle_sec=0,
                sensitivity=VAD_RETRY_SENSITIVITY,
            )
        return path

    duration_sec = max(0.5, float(duration_sec or RECORD_FIXED_SEC))
    boost_capture_volume()
    LISTEN_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(wav_path) if wav_path else DEFAULT_RECORD_WAV

    device, capture_rate = _resolve_record_settings(sd)
    samples = int(duration_sec * capture_rate)
    audio = sd.rec(
        samples,
        samplerate=capture_rate,
        channels=RECORD_CHANNELS,
        dtype="int16",
        device=device,
    )
    sd.wait()

    audio = _enhance_audio_for_asr(np.asarray(audio, dtype="int16").reshape(-1))
    if capture_rate != ASR_SAMPLE_RATE:
        audio = _resample_int16(audio, capture_rate, ASR_SAMPLE_RATE)
    _write_wav(out, audio, ASR_SAMPLE_RATE)
    return out


def recognize_wav(wav_path, backend="auto"):
    if wav_path is None:
        return ""

    wav_path = Path(wav_path)
    if not wav_path.exists() or wav_path.stat().st_size <= 44:
        return ""

    backend = (backend or "auto").lower()
    if backend == "auto":
        backend = "tongyi" if TONGYI_API_KEY else "input"

    if backend == "tongyi":
        return _recognize_tongyi(wav_path)
    if backend == "input":
        return _recognize_input_fallback()
    raise ValueError(f"未知 ASR 后端: {backend}")


def listen_once(duration_sec=4.0, backend="auto", wav_path=None, echo_print=False, settle_sec=None):
    boost_capture_volume()
    if echo_print:
        print(TEXT_LISTEN_PROMPT)
        sys.stdout.flush()
    path = record_audio(duration_sec=duration_sec, wav_path=wav_path, settle_sec=settle_sec)
    text = recognize_wav(path, backend=backend)
    if echo_print:
        if text:
            print(f"[语音识别] {text}")
        else:
            print(f"[语音识别] {TEXT_LISTEN_EMPTY}")
        sys.stdout.flush()
    return text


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
    asr_error = {"message": ""}

    class Callback(RecognitionCallback):
        def on_event(self, result: RecognitionResult) -> None:
            sentence = result.get_sentence()
            if "text" in sentence and RecognitionResult.is_sentence_end(sentence):
                result_text["value"] = sentence["text"]

        def on_error(self, result: RecognitionResult) -> None:
            asr_error["message"] = getattr(result, "message", str(result))

    recognition = Recognition(
        model=model,
        format="wav",
        sample_rate=ASR_SAMPLE_RATE,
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
    if asr_error["message"]:
        print(f"[语音识别] ASR 失败: {asr_error['message']}")
        sys.stdout.flush()
        return ""
    return result_text["value"].strip()


def _in_jupyter():
    try:
        from IPython import get_ipython

        return get_ipython().__class__.__name__ == "ZMQInteractiveShell"
    except Exception:
        return False
