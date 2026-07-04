# -*- coding: utf-8 -*-
"""Dify RAG 未命中时：推断物料 → 爬取 → 更新知识库 → 重新问答。"""

import re
import sys
from pathlib import Path

_crawler_dir = Path(__file__).resolve().parent
if str(_crawler_dir) not in sys.path:
    sys.path.insert(0, str(_crawler_dir))

_qr_dir = _crawler_dir.parent / "qr"
if _qr_dir.is_dir() and str(_qr_dir) not in sys.path:
    sys.path.insert(0, str(_qr_dir))

_dify_dir = _crawler_dir.parent / "dify"
if _dify_dir.is_dir() and str(_dify_dir) not in sys.path:
    sys.path.insert(0, str(_dify_dir))

from material_db import get_material_info, load_materials
from runtime_gate import set_crawling

from crawler_api import run_knowledge_update, session
from crawler_config import TEXT_CRAWL_UPDATING

# 知识库未命中时的典型回复片段（Dify 未返回检索片段时的兜底）
RAG_MISS_PHRASES = (
    "抱歉",
    "无法找到",
    "没有找到",
    "未找到",
    "不清楚",
    "不在知识库",
    "无法回答",
    "没有相关",
    "不了解",
    "不知道",
    "未收录",
    "无法从",
    "没有足够",
    "知识库中无",
)


def _normalize(text):
    return re.sub(r"\s+", "", (text or "").strip())


def infer_material_ids(question):
    """从用户问题推断相关物料 ID，找不到则返回 None（表示更新全部）。"""
    norm = _normalize(question)
    if not norm:
        return None

    info = get_material_info(norm)
    if info:
        return [info["id"]]

    matched = []
    for material_id, item in load_materials().items():
        name = _normalize(item.get("name", ""))
        mid = _normalize(material_id)
        if mid in norm or norm in mid:
            matched.append(material_id)
            continue
        if name and (name in norm or norm in name):
            matched.append(material_id)
            continue
        # 关键词：轴承、垫片、短管、螺母、电磁阀
        for kw in re.findall(r"[\u4e00-\u9fff]{2,}", name):
            if len(kw) >= 2 and kw in norm:
                matched.append(material_id)
                break

    if matched:
        return list(dict.fromkeys(matched))
    return None


def is_rag_miss(chat_result):
    """
    判断 Dify 是否未从知识库检索到有效内容。

    chat_result: dify_api.chat_with_meta 的返回值 dict。
    """
    resources = chat_result.get("retriever_resources")
    if resources:
        return False

    answer = (chat_result.get("answer") or "").strip()
    if resources is not None and len(resources) == 0:
        return True

    if not answer:
        return True

    return any(p in answer for p in RAG_MISS_PHRASES)


def auto_update_and_reanswer(
    question,
    chat_fn,
    conversation_id="",
    speak_fn=None,
    project_dir=None,
    upload_dify=True,
):
    """
    先问答；若知识库未命中则爬取更新后再次问答。

    chat_fn: callable(question, conversation_id) -> chat_result dict
    返回最终 chat_result。
    """
    project_dir = Path(project_dir) if project_dir else _crawler_dir.parent

    first = chat_fn(question, conversation_id)
    if not is_rag_miss(first):
        return first

    if session.is_syncing():
        print("[crawler] 知识库正在更新中，跳过重复触发")
        return first

    material_ids = infer_material_ids(question)
    scope = "、".join(material_ids) if material_ids else "全部物料"
    print(f"[crawler] 知识库未命中，准备爬取更新: {scope}")

    if speak_fn:
        speak_fn(TEXT_CRAWL_UPDATING)
    else:
        print(f"[crawler] {TEXT_CRAWL_UPDATING}")

    set_crawling(True)
    try:
        run_knowledge_update(
            project_dir=project_dir,
            speak_fn=None,
            upload_dify=upload_dify,
            material_ids=material_ids,
        )
    finally:
        set_crawling(False)

    conv_id = first.get("conversation_id") or conversation_id
    second = chat_fn(question, conv_id)
    second["auto_kb_updated"] = True
    return second
