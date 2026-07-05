# -*- coding: utf-8 -*-
"""
Dify 知识库 API：同步物料知识库 Markdown。

append 模式（推荐）：
  1. 本地 Markdown 仅在文末追加爬取内容，不改动已有章节
  2. 对固定 document_id 调用 update-by-file 上传合并后的完整文件
  → Dify 侧原有分段会被重建，但文件内容 = 旧正文 + 文末追加，语义上是「后面添加」

说明：Dify 官方 POST .../segments（分段追加）在云端免费版返回 403，需付费套餐。
"""

import json
import sys
import time
from pathlib import Path

import requests

_dify_dir = Path(__file__).resolve().parent.parent / "dify"
if _dify_dir.is_dir() and str(_dify_dir) not in sys.path:
    sys.path.insert(0, str(_dify_dir))

from dify_config import (
    DIFY_BASE_URL,
    DIFY_DATASET_API_KEY,
    DIFY_DATASET_ID,
    DIFY_KB_DOCUMENT_ID,
    DIFY_KB_SYNC_MODE,
)

from crawler_config import (
    DIFY_KB_DOC_NAME,
    INDEXING_POLL_INTERVAL,
    INDEXING_TIMEOUT,
    KB_PATH,
    REQUEST_TIMEOUT,
)


class DifyKbSyncError(RuntimeError):
    pass


def is_kb_configured():
    return bool(DIFY_DATASET_ID and DIFY_DATASET_API_KEY and DIFY_BASE_URL)


def _base_url():
    base = DIFY_BASE_URL.rstrip("/")
    if base.endswith("/v1"):
        return base
    return f"{base}/v1"


def _headers():
    return {"Authorization": f"Bearer {DIFY_DATASET_API_KEY}"}


def _process_data_payload():
    return json.dumps(
        {
            "indexing_technique": "high_quality",
            "doc_form": "text_model",
            "process_rule": {"mode": "automatic"},
        }
    )


def _doc_display_name(doc):
    name = doc.get("name")
    if name:
        return name
    detail = doc.get("data_source_detail_dict") or {}
    upload = detail.get("upload_file") or {}
    return upload.get("name") or ""


def _extract_batch(body):
    batch = body.get("batch")
    if batch:
        return str(batch)
    raise DifyKbSyncError(f"Dify 响应缺少 batch 字段，无法跟踪索引: {str(body)[:300]}")


def list_documents(page=1, limit=50):
    url = f"{_base_url()}/datasets/{DIFY_DATASET_ID}/documents"
    resp = requests.get(
        url,
        headers=_headers(),
        params={"page": page, "limit": limit},
        timeout=REQUEST_TIMEOUT,
    )
    if resp.status_code != 200:
        raise DifyKbSyncError(f"列出文档失败 ({resp.status_code}): {resp.text[:200]}")
    return resp.json().get("data", [])


def find_document_by_name(doc_name):
    for doc in list_documents():
        if _doc_display_name(doc) == doc_name:
            return doc
    return None


def resolve_document_id(doc_name=None):
    """优先使用 dify_config 里配置的 DIFY_KB_DOCUMENT_ID。"""
    if DIFY_KB_DOCUMENT_ID:
        return DIFY_KB_DOCUMENT_ID
    doc_name = doc_name or DIFY_KB_DOC_NAME
    doc = find_document_by_name(doc_name)
    return doc["id"] if doc else None


def _create_document_by_file(kb_path, doc_name):
    url = f"{_base_url()}/datasets/{DIFY_DATASET_ID}/document/create-by-file"
    with open(kb_path, "rb") as f:
        resp = requests.post(
            url,
            headers=_headers(),
            files={"file": (doc_name, f, "text/markdown")},
            data={"data": _process_data_payload()},
            timeout=REQUEST_TIMEOUT,
        )
    if resp.status_code not in (200, 201):
        raise DifyKbSyncError(f"创建知识库文档失败 ({resp.status_code}): {resp.text[:300]}")
    body = resp.json()
    batch = _extract_batch(body)
    print(f"[crawler] 知识库文档已创建: {doc_name}, batch={batch}")
    return batch


def _update_document_by_file(document_id, kb_path, doc_name):
    url = f"{_base_url()}/datasets/{DIFY_DATASET_ID}/documents/{document_id}/update-by-file"
    with open(kb_path, "rb") as f:
        resp = requests.post(
            url,
            headers=_headers(),
            files={"file": (doc_name, f, "text/markdown")},
            data={"data": _process_data_payload()},
            timeout=REQUEST_TIMEOUT,
        )
    if resp.status_code not in (200, 201):
        raise DifyKbSyncError(f"更新知识库文档失败 ({resp.status_code}): {resp.text[:300]}")
    body = resp.json()
    batch = _extract_batch(body)
    mode_hint = "（文末已追加，原文章节保留）" if DIFY_KB_SYNC_MODE == "append" else ""
    print(f"[crawler] 知识库文档已更新: {doc_name}, id={document_id}, batch={batch} {mode_hint}")
    return batch


def upload_knowledge_file(kb_path=None, doc_name=None, document_id=None):
    if not is_kb_configured():
        raise DifyKbSyncError("请先在 dify/dify_config.py 配置 DIFY_DATASET_ID 与 DIFY_DATASET_API_KEY")

    kb_path = Path(kb_path) if kb_path else KB_PATH
    doc_name = doc_name or DIFY_KB_DOC_NAME
    if not kb_path.is_file():
        raise DifyKbSyncError(f"未找到知识库文件: {kb_path}")

    document_id = document_id or resolve_document_id(doc_name)
    if document_id:
        return _update_document_by_file(document_id, kb_path, doc_name)
    return _create_document_by_file(kb_path, doc_name)


def wait_indexing(batch_id, timeout=None, poll_interval=None):
    if not batch_id:
        return True

    timeout = timeout if timeout is not None else INDEXING_TIMEOUT
    poll_interval = poll_interval if poll_interval is not None else INDEXING_POLL_INTERVAL
    url = f"{_base_url()}/datasets/{DIFY_DATASET_ID}/documents/{batch_id}/indexing-status"
    deadline = time.time() + timeout
    empty_rounds = 0

    while time.time() < deadline:
        resp = requests.get(url, headers=_headers(), timeout=REQUEST_TIMEOUT)
        if resp.status_code == 404:
            raise DifyKbSyncError(
                f"索引 batch 不存在 ({batch_id})，请检查上传响应中的 batch 字段"
            )
        if resp.status_code != 200:
            raise DifyKbSyncError(f"查询索引状态失败 ({resp.status_code}): {resp.text[:200]}")

        items = resp.json().get("data") or []
        if not items:
            empty_rounds += 1
            if empty_rounds >= 10:
                print("[crawler] 索引状态长期为空，跳过等待（文件可能已上传）")
                return False
            time.sleep(poll_interval)
            continue

        empty_rounds = 0
        statuses = [item.get("indexing_status") for item in items]
        progress = ", ".join(
            f"{item.get('id', '?')[:8]}…={item.get('indexing_status')}"
            for item in items
        )
        print(f"[crawler] 索引进度: {progress}")

        if all(s == "completed" for s in statuses):
            print("[crawler] Dify 知识库索引完成")
            return True
        if any(s == "error" for s in statuses):
            errors = [item.get("error") for item in items if item.get("error")]
            raise DifyKbSyncError(f"Dify 知识库索引失败: {errors or statuses}")
        time.sleep(poll_interval)

    print(f"[crawler] Dify 索引等待超时 ({timeout}s)，继续后续流程")
    return False


def sync_kb_to_dify(kb_path=None, doc_name=None, wait_for_indexing=True):
    """
    将本地 Markdown 同步到 Dify 指定文档。

    返回: {"batch": str, "indexing_complete": bool}
    """
    batch = upload_knowledge_file(kb_path=kb_path, doc_name=doc_name)
    indexing_complete = True
    if wait_for_indexing:
        indexing_complete = bool(wait_indexing(batch))
    return {"batch": batch, "indexing_complete": indexing_complete}
