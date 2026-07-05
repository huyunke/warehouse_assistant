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

# 知识库未命中时的典型回复片段（Dify 未返回检索片段时的兜底）
RAG_MISS_PHRASES = (
    "抱歉",
    "无法找到",
    "没有找到",
    "未找到",
    "未找到相关",
    "未找到资料",
    "未提供",
    "知识库未提供",
    "无法提供",
    "没有提供",
    "暂无",
    "不清楚",
    "不在知识库",
    "无法回答",
    "没有相关",
    "没有信息",
    "不了解",
    "不知道",
    "未收录",
    "无法从",
    "没有足够",
    "知识库中无",
    "知识库中没有",
    "知识库暂无",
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
        # 型号片段：6205、M8、DN25 等
        for part in re.findall(r"[A-Za-z0-9]+", material_id):
            if len(part) >= 3 and part.upper() in norm.upper():
                matched.append(material_id)
                break
        if material_id in matched:
            continue
        if name and (name in norm or norm in name):
            matched.append(material_id)
            continue
        # 名称片段：如「法兰密封垫片」→「垫片」可匹配「柔性石墨复合垫片」
        for frag_len in range(2, min(5, len(name) + 1)):
            hit = False
            for i in range(len(name) - frag_len + 1):
                if name[i : i + frag_len] in norm:
                    matched.append(material_id)
                    hit = True
                    break
            if hit:
                break
        if material_id in matched:
            continue
        # 关键词：轴承、垫片、短管、螺母、电磁阀
        for kw in re.findall(r"[\u4e00-\u9fff]{2,}", name):
            if len(kw) >= 2 and kw in norm:
                matched.append(material_id)
                break

    if matched:
        return list(dict.fromkeys(matched))
    return None


def _format_crawled_answer(records, material_ids=None):
    """Dify 仍答不上时，用刚爬到的规格表拼播报文案。"""
    if not records:
        return ""

    ids = material_ids or list(records.keys())
    parts = []
    for mid in ids:
        record = records.get(mid)
        if not record:
            continue
        name = record.get("name") or mid
        lines = [f"{name}（{mid}）"]
        for param, value in record.get("spec_table") or []:
            lines.append(f"{param}：{value}")
        parts.append("，".join(lines))

    if not parts:
        return ""
    return "已更新本地知识库，公开规格如下：" + "；".join(parts)


def is_rag_miss(chat_result):
    """
    判断 Dify 是否未从知识库得到有效答案。

    检索到片段但回答仍是「未找到…」时，也视为未命中（需触发爬取更新）。
    chat_result: dify_api.chat_with_meta 的返回值 dict。
    """
    answer = (chat_result.get("answer") or "").strip()
    resources = chat_result.get("retriever_resources")

    if answer and any(p in answer for p in RAG_MISS_PHRASES):
        return True

    if not answer:
        return True

    if resources is not None and len(resources) == 0:
        return True

    if resources:
        return False

    return False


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

    set_crawling(True)
    records = {}
    try:
        records = run_knowledge_update(
            project_dir=project_dir,
            speak_fn=speak_fn,
            upload_dify=upload_dify,
            material_ids=material_ids,
        )
    finally:
        set_crawling(False)

    conv_id = first.get("conversation_id") or conversation_id
    try:
        second = chat_fn(question, conv_id)
    except Exception as exc:
        print(f"[crawler] Dify 二次问答失败: {exc}")
        second = {"answer": "", "conversation_id": conv_id, "retriever_resources": []}

    if is_rag_miss(second):
        local = _format_crawled_answer(records, material_ids)
        if local:
            second["answer"] = local

    second["auto_kb_updated"] = True
    return second
