# -*- coding: utf-8 -*-
"""
Dify 语音桥接：供主 Notebook 的 handle_voice_command 调用。

优先级（由主程序保证）：
  1. 出入库指令（出库/入库/结束…）→ stock_api
  2. 跟随指令（小车跟随/停止跟随）→ 主程序
  3. 其余问题 → Dify RAG（仅 gate 允许时）

主 Notebook「慧储行者加语音交互加出入库.ipynb」已接入。
"""

import re

from dify_api import DifyChatError, chat, is_configured
from dify_config import (
    KEEP_CONVERSATION,
    TEXT_DIFY_BUSY_INBOUND,
    TEXT_DIFY_BUSY_OUTBOUND,
    TEXT_DIFY_BUSY_PATROL,
    TEXT_DIFY_BUSY_QR,
    TEXT_DIFY_BUSY_QR_MODE,
    TEXT_DIFY_BUSY_CRAWLING,
    TEXT_DIFY_ERROR,
    TEXT_XIAOMAI_WAKE_BUSY_IN,
    TEXT_XIAOMAI_WAKE_BUSY_OUT,
    TEXT_XIAOMAI_WAKE_BUSY_PATROL,
    TEXT_XIAOMAI_WAKE_BUSY_QR,
    TEXT_XIAOMAI_WAKE_BUSY_QR_MODE,
)
from runtime_gate import allow_dify, gate, sync_stock_session


_conversation_id = ""


def _normalize(text):
    return re.sub(r"\s+", "", (text or "").strip())


def _busy_reply():
    reason = gate.block_reason()
    if reason == "qr_scanning":
        return TEXT_DIFY_BUSY_QR
    if reason == "qr_mode":
        return TEXT_DIFY_BUSY_QR_MODE
    if reason == "crawling":
        return TEXT_DIFY_BUSY_CRAWLING
    if reason == "patrol":
        return TEXT_DIFY_BUSY_PATROL
    if reason == "outbound":
        return TEXT_DIFY_BUSY_OUTBOUND
    if reason == "inbound":
        return TEXT_DIFY_BUSY_INBOUND
    return TEXT_DIFY_ERROR


def xiaomai_wake_blocked_reply():
    """小麦小麦唤醒被拒绝时的播报（与 allow_dify 门控一致）。"""
    reason = gate.block_reason()
    if reason == "qr_scanning":
        return TEXT_XIAOMAI_WAKE_BUSY_QR
    if reason == "qr_mode":
        return TEXT_XIAOMAI_WAKE_BUSY_QR_MODE
    if reason == "patrol":
        return TEXT_XIAOMAI_WAKE_BUSY_PATROL
    if reason == "outbound":
        return TEXT_XIAOMAI_WAKE_BUSY_OUT
    if reason == "inbound":
        return TEXT_XIAOMAI_WAKE_BUSY_IN
    return None


def try_dify_voice(user_text, stock_session=None):
    """
    尝试用 Dify 回答用户语音。

    返回:
        None  — 空输入，交给主程序忽略
        str   — 已处理（含被门控拒绝、Dify 回答、退出语）
    """
    global _conversation_id

    user_text = (user_text or "").strip()
    if not user_text:
        return None

    sync_stock_session(stock_session)

    if not allow_dify():
        return _busy_reply()

    if not is_configured():
        return TEXT_DIFY_ERROR

    conv_id = _conversation_id if KEEP_CONVERSATION else ""
    try:
        answer, new_id = chat(user_text, conversation_id=conv_id)
    except DifyChatError as exc:
        msg = str(exc)
        if "无法连接 Dify" in msg or "网络错误" in msg or "超时" in msg:
            return TEXT_DIFY_ERROR
        return msg

    if KEEP_CONVERSATION and new_id:
        _conversation_id = new_id

    return answer or TEXT_DIFY_ERROR


def reset_conversation():
    global _conversation_id
    _conversation_id = ""
