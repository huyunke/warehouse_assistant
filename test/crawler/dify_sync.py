# -*- coding: utf-8 -*-
"""Dify 知识库 API：上传物料知识库 Markdown。"""

import json
import sys
import time
from pathlib import Path

import requests

_dify_dir = Path(__file__).resolve().parent.parent / "dify"
if _dify_dir.is_dir() and str(_dify_dir) not in sys.path:
    sys.path.insert(0, str(_dify_dir))

from dify_config import DIFY_BASE_URL, DIFY_DATASET_API_KEY, DIFY_DATASET_ID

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


def delete_document(document_id):
    url = f"{_base_url()}/datasets/{DIFY_DATASET_ID}/documents/{document_id}"
    resp = requests.delete(url, headers=_headers(), timeout=REQUEST_TIMEOUT)
    if resp.status_code not in (200, 204):
        raise DifyKbSyncError(f"删除文档失败 ({resp.status_code}): {resp.text[:200]}")


def _remove_existing_doc(doc_name):
    removed = 0
    for doc in list_documents():
        name = doc.get("name") or doc.get("data_source_detail_dict", {}).get("upload_file", {}).get("name")
        if name == doc_name:
            delete_document(doc["id"])
            removed += 1
            print(f"[crawler] 已删除旧知识库文档: {doc_name}")
    return removed


def upload_knowledge_file(kb_path=None, doc_name=None):
    if not is_kb_configured():
        raise DifyKbSyncError("请先在 dify/dify_config.py 配置 DIFY_DATASET_ID 与 DIFY_DATASET_API_KEY")

    kb_path = Path(kb_path) if kb_path else KB_PATH
    doc_name = doc_name or DIFY_KB_DOC_NAME
    if not kb_path.is_file():
        raise DifyKbSyncError(f"未找到知识库文件: {kb_path}")

    _remove_existing_doc(doc_name)

    url = f"{_base_url()}/datasets/{DIFY_DATASET_ID}/document/create-by-file"
    data_payload = json.dumps(
        {
            "indexing_technique": "high_quality",
            "process_rule": {"mode": "automatic"},
            "name": doc_name,
        }
    )

    with open(kb_path, "rb") as f:
        resp = requests.post(
            url,
            headers=_headers(),
            files={"file": (doc_name, f, "text/markdown")},
            data={"data": data_payload},
            timeout=REQUEST_TIMEOUT,
        )

    if resp.status_code not in (200, 201):
        raise DifyKbSyncError(f"上传知识库失败 ({resp.status_code}): {resp.text[:300]}")

    body = resp.json()
    batch = body.get("batch") or body.get("document", {}).get("id")
    if not batch:
        doc = body.get("document") or {}
        batch = doc.get("batch") or doc.get("id")
    print(f"[crawler] 知识库已上传: {doc_name}, batch={batch}")
    return batch


def wait_indexing(batch_id, timeout=None, poll_interval=None):
    if not batch_id:
        return True

    timeout = timeout if timeout is not None else INDEXING_TIMEOUT
    poll_interval = poll_interval if poll_interval is not None else INDEXING_POLL_INTERVAL
    url = f"{_base_url()}/datasets/{DIFY_DATASET_ID}/documents/{batch_id}/indexing-status"
    deadline = time.time() + timeout

    while time.time() < deadline:
        resp = requests.get(url, headers=_headers(), timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            raise DifyKbSyncError(f"查询索引状态失败 ({resp.status_code}): {resp.text[:200]}")

        items = resp.json().get("data") or []
        if not items:
            time.sleep(poll_interval)
            continue

        statuses = [item.get("indexing_status") for item in items]
        if all(s == "completed" for s in statuses):
            print("[crawler] Dify 知识库索引完成")
            return True
        if any(s == "error" for s in statuses):
            raise DifyKbSyncError("Dify 知识库索引失败")
        time.sleep(poll_interval)

    raise DifyKbSyncError("Dify 知识库索引超时")


def sync_kb_to_dify(kb_path=None, doc_name=None):
    batch = upload_knowledge_file(kb_path=kb_path, doc_name=doc_name)
    wait_indexing(batch)
    return batch
