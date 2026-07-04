# -*- coding: utf-8 -*-
"""
Dify RAG 语音助手：听 → Dify 问答 → TTS 播报。

示例:
    from load_project import setup_dify_paths
    setup_dify_paths()

    from dify_assistant import DifyVoiceAssistant
    assistant = DifyVoiceAssistant()
    assistant.run_loop()
"""

import re
import sys

from dify_api import DifyChatError, chat, is_configured
from dify_config import (
    EXIT_KEYWORDS,
    KEEP_CONVERSATION,
    TEXT_DIFY_ERROR,
    TEXT_GOODBYE,
    TEXT_LISTEN_EMPTY,
    TEXT_WELCOME,
)
from runtime_gate import allow_dify
from voice_bridge import _busy_reply
from listen_api import listen_once
from listen_config import TEXT_LISTEN_PROMPT
from speech_api import WarehouseSpeaker


def _normalize(text):
    return re.sub(r"\s+", "", (text or "").strip())


def _is_exit(text):
    norm = _normalize(text)
    return any(k in norm for k in EXIT_KEYWORDS)


class DifyVoiceAssistant:
    """麦克风 → 通义 ASR → Dify RAG → 通义 TTS。"""

    def __init__(self, speaker=None, asr_backend="auto", settle_sec=None):
        if not is_configured():
            print("[Dify] 警告: 未配置 DIFY_API_KEY，请在 dify/dify_config.py 填写")
            sys.stdout.flush()
        self.speaker = speaker or WarehouseSpeaker(backend="yahboom")
        self.asr_backend = asr_backend
        self.settle_sec = settle_sec
        self.conversation_id = ""

    def listen(self):
        print(TEXT_LISTEN_PROMPT)
        sys.stdout.flush()
        text = listen_once(
            backend=self.asr_backend,
            echo_print=False,
            settle_sec=self.settle_sec,
        )
        if text:
            print(f"[语音识别] {text}")
        else:
            print(f"[语音识别] {TEXT_LISTEN_EMPTY}")
        sys.stdout.flush()
        return text

    def ask(self, user_text):
        """调用 Dify，返回回答文字。"""
        user_text = (user_text or "").strip()
        if not user_text:
            return TEXT_LISTEN_EMPTY

        if _is_exit(user_text):
            return TEXT_GOODBYE

        if not allow_dify():
            return _busy_reply()

        conv_id = self.conversation_id if KEEP_CONVERSATION else ""
        try:
            answer, new_id = chat(user_text, conversation_id=conv_id)
        except DifyChatError as exc:
            print(f"[Dify] {exc}")
            sys.stdout.flush()
            return TEXT_DIFY_ERROR

        if KEEP_CONVERSATION and new_id:
            self.conversation_id = new_id

        return answer or TEXT_DIFY_ERROR

    def respond_once(self, user_text):
        reply = self.ask(user_text)
        if reply == TEXT_GOODBYE:
            self.speaker.speak(reply)
            return reply, True
        self.speaker.speak(reply)
        return reply, False

    def run_once(self):
        """听一句 → Dify 回答 → 播报。"""
        user_text = self.listen()
        reply, should_exit = self.respond_once(user_text)
        return reply, should_exit

    def run_loop(self, max_rounds=None):
        """连续多轮，说「退出」结束。"""
        self.speaker.speak(TEXT_WELCOME)
        round_no = 0
        while max_rounds is None or round_no < max_rounds:
            round_no += 1
            print(f"\n===== 第 {round_no} 轮 =====")
            sys.stdout.flush()
            user_text = self.listen()
            reply, should_exit = self.respond_once(user_text)
            if should_exit:
                break
        print("Dify 语音交互结束")
        sys.stdout.flush()

    def ask_text(self, user_text):
        """纯文字问答（不录音、不播报），便于调试。"""
        return self.ask(user_text)
