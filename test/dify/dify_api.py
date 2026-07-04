# -*- coding: utf-8 -*-
"""调用 Dify 聊天助手 API（纯文本 RAG，无图片）。"""

import re
import sys

import requests

from dify_config import (
    DIFY_API_KEY,
    DIFY_BASE_URL,
    DIFY_USER_ID,
    REQUEST_TIMEOUT,
    TEXT_DIFY_NOT_CONFIGURED,
)


class DifyChatError(RuntimeError):
    """Dify 请求失败。"""


def is_configured():
    return bool(DIFY_API_KEY and DIFY_BASE_URL)


def _api_url():
    base = DIFY_BASE_URL.rstrip("/")
    if base.endswith("/v1"):
        return f"{base}/chat-messages"
    return f"{base}/v1/chat-messages"


def _headers():
    return {
        "Authorization": f"Bearer {DIFY_API_KEY}",
        "Content-Type": "application/json",
    }


def _tts_friendly(text):
    """TTS 播报前处理符号：避免「-」被读成「减」。"""
    if not text:
        return text
    # 数值范围：21.6-26.4 → 21.6至26.4
    text = re.sub(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)", r"\1至\2", text)
    # 负值：-30°C → 负30°C
    text = re.sub(r"(?<![0-9.])-(?=\d)", "负", text)
    # 编码/型号连字符：BRG-6205 → BRG杠6205
    text = text.replace("-", "杠")
    return text


def _clean_answer(text):
    """去掉 Markdown 符号，便于 TTS 播报。"""
    if not text:
        return ""
    text = re.sub(r"```[\s\S]*?```", "", text)
    text = text.replace("**", "").replace("*", "")
    text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{2,}", "；", text)
    text = text.replace("\n", "，")
    text = _tts_friendly(text.strip())
    return text


def _extract_retriever_resources(data):
    meta = data.get("metadata") or {}
    return meta.get("retriever_resources") or data.get("retriever_resources") or []


def chat_with_meta(question, conversation_id=""):
    """
    向 Dify 发送问题，返回完整结果 dict。

    字段: answer, conversation_id, retriever_resources, raw
    """
    question = (question or "").strip()
    if not question:
        return {
            "answer": "",
            "conversation_id": conversation_id,
            "retriever_resources": [],
            "raw": {},
        }

    if not is_configured():
        raise DifyChatError(TEXT_DIFY_NOT_CONFIGURED)

    payload = {
        "inputs": {},
        "query": question,
        "response_mode": "blocking",
        "user": DIFY_USER_ID,
    }
    if conversation_id:
        payload["conversation_id"] = conversation_id

    try:
        resp = requests.post(
            _api_url(),
            headers=_headers(),
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
    except requests.exceptions.ConnectionError as exc:
        raise DifyChatError(f"无法连接 Dify 服务 {DIFY_BASE_URL}") from exc
    except requests.exceptions.Timeout as exc:
        raise DifyChatError("Dify 请求超时，请稍后重试") from exc
    except requests.exceptions.RequestException as exc:
        raise DifyChatError(f"网络错误: {exc}") from exc

    if resp.status_code != 200:
        detail = resp.text[:200] if resp.text else resp.status_code
        raise DifyChatError(f"Dify 返回错误 ({resp.status_code}): {detail}")

    data = resp.json()
    answer = _clean_answer(data.get("answer", ""))
    new_id = data.get("conversation_id") or conversation_id
    return {
        "answer": answer,
        "conversation_id": new_id,
        "retriever_resources": _extract_retriever_resources(data),
        "raw": data,
    }


def chat(question, conversation_id=""):
    """
    向 Dify 发送问题。

    返回 (answer, conversation_id)。
    """
    result = chat_with_meta(question, conversation_id)
    return result["answer"], result["conversation_id"]


def test_connection(question="仓库有几种物料"):
    """测试 Dify 连通性，打印结果并返回答案。"""
    print(f"[Dify] 地址: {DIFY_BASE_URL}")
    print(f"[Dify] 测试问题: {question}")
    sys.stdout.flush()
    answer, conv_id = chat(question)
    print(f"[Dify] 回答: {answer}")
    if conv_id:
        print(f"[Dify] conversation_id: {conv_id}")
    sys.stdout.flush()
    return answer
