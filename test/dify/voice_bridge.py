# -*- coding: utf-8 -*-
"""
Dify 语音桥接：供主 Notebook 的 handle_voice_command 调用。

问答模式（小麦小麦）下：
  1. 先向 Dify 提问
  2. 若知识库未命中 → 爬虫抓取 → 更新知识库 → Dify 重新检索并生成回答
"""

import re
import sys
from pathlib import Path

_dify_dir = Path(__file__).resolve().parent
_crawler_dir = _dify_dir.parent / "crawler"
if _crawler_dir.is_dir() and str(_crawler_dir) not in sys.path:
    sys.path.insert(0, str(_crawler_dir))

from dify_api import DifyChatError, chat_with_meta, is_configured
from dify_config import (
    AUTO_UPDATE_KB_ON_MISS,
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
from kb_auto_update import auto_update_and_reanswer, is_rag_miss
from runtime_gate import allow_dify, gate, sync_stock_session

_conversation_id = ""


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


def try_dify_voice(
    user_text,
    stock_session=None,
    speak_fn=None,
    project_dir=None,
    auto_update_kb=None,
):
    """
    问答模式下回答用户语音；知识库未命中时自动爬取更新后再答。

    返回:
        None  — 空输入
        str   — 回答或错误提示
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

    auto_update = AUTO_UPDATE_KB_ON_MISS if auto_update_kb is None else auto_update_kb
    conv_id = _conversation_id if KEEP_CONVERSATION else ""

    def _chat(question, conversation_id):
        return chat_with_meta(question, conversation_id)

    try:
        if auto_update and speak_fn and project_dir:
            result = auto_update_and_reanswer(
                user_text,
                _chat,
                conversation_id=conv_id,
                speak_fn=speak_fn,
                project_dir=project_dir,
            )
        else:
            result = _chat(user_text, conv_id)

        if KEEP_CONVERSATION and result.get("conversation_id"):
            _conversation_id = result["conversation_id"]

        if result.get("auto_kb_updated"):
            src = result.get("answer_source", "dify")
            print(f"[Dify] 知识库已自动更新，回答来源: {src}")

        answer = result.get("answer") or ""
        if not answer and is_rag_miss(result):
            return "抱歉，知识库中暂无相关信息，更新后仍未找到答案。"
        return answer or TEXT_DIFY_ERROR

    except DifyChatError as exc:
        msg = str(exc)
        print(f"[Dify] 请求失败: {msg}")
        if "无法连接 Dify" in msg or "网络错误" in msg or "超时" in msg:
            return TEXT_DIFY_ERROR
        return msg


def reset_conversation():
    global _conversation_id
    _conversation_id = ""
