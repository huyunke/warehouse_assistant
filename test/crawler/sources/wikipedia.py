# -*- coding: utf-8 -*-
"""维基百科 REST API：补充用途说明（公开、免费、JSON）。"""

import requests

from crawler_config import REQUEST_TIMEOUT

WIKI_API = "https://zh.wikipedia.org/api/rest_v1/page/summary/{title}"


def fetch_summary(wiki_title):
    """
    获取维基百科词条摘要。

    返回 extract 文本，失败返回空字符串。
    """
    title = (wiki_title or "").strip()
    if not title:
        return ""

    url = WIKI_API.format(title=title)
    try:
        resp = requests.get(
            url,
            timeout=REQUEST_TIMEOUT,
            headers={"User-Agent": "WarehouseAssistant/1.0 (education project)"},
        )
        if resp.status_code != 200:
            return ""
        data = resp.json()
        return (data.get("extract") or "").strip()
    except requests.RequestException:
        return ""


def enrich_usage(usage, wiki_title, max_len=120):
    """将维基摘要截断后追加到用途说明。"""
    summary = fetch_summary(wiki_title)
    if not summary:
        return usage

    snippet = summary.replace("\n", " ")
    if len(snippet) > max_len:
        snippet = snippet[: max_len - 1] + "…"

    base = (usage or "").strip()
    if snippet in base:
        return base
    if base:
        return f"{base}（公开资料：{snippet}）"
    return f"公开资料：{snippet}"
