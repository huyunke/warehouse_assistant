# -*- coding: utf-8 -*-
"""
Dify RAG 未命中时：推断物料 → 爬取 → 更新知识库 → Dify 重新检索并生成回答。

标准流程：
  1. 首次 Dify 问答（知识库未命中）
  2. 爬虫抓取公开规格 → 合并本地 Markdown → 上传 Dify
  3. 等待索引可用后，再次调用 Dify（新会话，避免沿用「未提供」上下文）
  4. 播报 Dify 基于更新后知识库生成的回答
"""

import re
import sys
import time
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
from crawler_config import DIFY_REANSWER_MAX_ATTEMPTS, DIFY_REANSWER_WAIT_SEC

TEXT_REANSWER_INDEXING = (
    "知识库已更新，索引建立中，请稍等几秒后再问一次。"
)

# 知识库未命中时的典型回复片段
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
        for part in re.findall(r"[A-Za-z0-9]+", material_id):
            if len(part) >= 3 and part.upper() in norm.upper():
                matched.append(material_id)
                break
        if material_id in matched:
            continue
        if name and (name in norm or norm in name):
            matched.append(material_id)
            continue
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
        for kw in re.findall(r"[\u4e00-\u9fff]{2,}", name):
            if len(kw) >= 2 and kw in norm:
                matched.append(material_id)
                break

    if matched:
        return list(dict.fromkeys(matched))
    return None


def _has_substantive_answer(answer):
    """回答里是否已包含具体规格数据（即便措辞带「未提供」前缀）。"""
    if not answer:
        return False
    return bool(
        re.search(
            r"(\d+[\d.\s]*(?:mm|MPa|kN|rpm|°C|℃|至|-\d+)|"
            r"GB/T|HG/T|ISO\s*\d|DN\d|PN\d|IP\d|"
            r"负?\d+至\d+)",
            answer,
            re.I,
        )
    )


def _build_requery(question, material_ids=None):
    """
    构造二次检索问句：指向「公开规格更新记录」段落，提高 Dify 命中率。
    """
    q = (question or "").strip().rstrip("？?")
    hints = [q, "请从知识库公开规格更新记录中检索"]
    if material_ids:
        hints.append("、".join(material_ids))
    norm = _normalize(question)
    for keyword in ("温度", "压力", "标准", "数据来源", "内径", "外径", "壁厚", "转速", "电压"):
        if keyword in norm:
            hints.append(keyword)
            break
    return "。".join(hints) + "。"


def is_rag_miss(chat_result):
    """
    判断 Dify 是否未从知识库得到有效答案。
    """
    answer = (chat_result.get("answer") or "").strip()
    resources = chat_result.get("retriever_resources") or []

    if resources and _has_substantive_answer(answer):
        return False

    if answer and any(p in answer for p in RAG_MISS_PHRASES):
        return True

    if not answer:
        return True

    if not resources:
        return True

    return False


def _log_retriever_preview(resources, limit=2):
    for i, item in enumerate(resources[:limit]):
        if not isinstance(item, dict):
            continue
        content = (item.get("content") or item.get("segment") or "")[:80]
        print(f"[crawler] 检索片段{i + 1}: {content}...")


def _dify_reanswer_after_update(question, chat_fn, material_ids=None, indexing_complete=True):
    """
    知识库更新后，用 Dify 重新检索并生成回答（可重试，等待索引就绪）。
    """
    last = None
    attempts = max(1, int(DIFY_REANSWER_MAX_ATTEMPTS))
    wait_sec = max(0, int(DIFY_REANSWER_WAIT_SEC))
    if not indexing_complete:
        wait_sec = max(wait_sec, 20)

    requery = _build_requery(question, material_ids)

    for attempt in range(1, attempts + 1):
        if attempt > 1 and wait_sec:
            print(f"[crawler] 等待 Dify 索引就绪 {wait_sec}s 后重试 ({attempt}/{attempts})")
            time.sleep(wait_sec)

        print(f"[crawler] Dify 更新后重新检索 ({attempt}/{attempts})")
        try:
            result = chat_fn(requery if attempt > 1 else question, "")
        except Exception as exc:
            print(f"[crawler] Dify 二次问答失败: {exc}")
            result = {"answer": "", "conversation_id": "", "retriever_resources": []}

        resources = result.get("retriever_resources") or []
        print(
            f"[crawler] Dify 二次回答: 检索片段 {len(resources)} 条, "
            f"未命中={is_rag_miss(result)}"
        )
        if resources:
            _log_retriever_preview(resources)

        if not is_rag_miss(result):
            result["answer_source"] = "dify"
            return result

        last = result
        if attempt == 1 and requery != question:
            print(f"[crawler] 将使用增强问句重试: {requery[:60]}...")

    if last is None:
        last = {"answer": "", "conversation_id": "", "retriever_resources": []}

    last["answer_source"] = "dify_indexing"
    last["answer"] = TEXT_REANSWER_INDEXING
    return last


def auto_update_and_reanswer(
    question,
    chat_fn,
    conversation_id="",
    speak_fn=None,
    project_dir=None,
    upload_dify=True,
):
    """
    先问答；若知识库未命中则爬取更新后，由 Dify 重新检索生成回答。

    chat_fn: callable(question, conversation_id) -> chat_result dict
    """
    project_dir = Path(project_dir) if project_dir else _crawler_dir.parent

    first = chat_fn(question, conversation_id)
    if not is_rag_miss(first):
        first["answer_source"] = "dify"
        return first

    if session.is_syncing():
        print("[crawler] 知识库正在更新中，跳过重复触发")
        return first

    material_ids = infer_material_ids(question)
    scope = "、".join(material_ids) if material_ids else "全部物料"
    print(f"[crawler] 知识库未命中，准备爬取更新: {scope}")

    set_crawling(True)
    indexing_complete = False
    try:
        update_result = run_knowledge_update(
            project_dir=project_dir,
            speak_fn=speak_fn,
            upload_dify=upload_dify,
            material_ids=material_ids,
        )
        indexing_complete = bool(update_result.get("indexing_complete"))
    finally:
        set_crawling(False)

    second = _dify_reanswer_after_update(
        question,
        chat_fn,
        material_ids=material_ids,
        indexing_complete=indexing_complete,
    )
    second["auto_kb_updated"] = True
    return second
