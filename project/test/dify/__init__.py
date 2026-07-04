# -*- coding: utf-8 -*-
"""Dify RAG 聊天机器人小车端集成。"""

from dify_api import chat, is_configured, test_connection
from dify_assistant import DifyVoiceAssistant
from runtime_gate import allow_dify, gate, set_qr_scanning, sync_stock_session
from voice_bridge import reset_conversation, try_dify_voice

__all__ = [
    "chat",
    "is_configured",
    "test_connection",
    "DifyVoiceAssistant",
    "allow_dify",
    "gate",
    "set_qr_scanning",
    "sync_stock_session",
    "try_dify_voice",
    "reset_conversation",
]
