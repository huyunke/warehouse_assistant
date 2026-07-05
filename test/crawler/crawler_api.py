# -*- coding: utf-8 -*-
"""爬虫与知识库同步主流程。"""

import threading
from pathlib import Path

import requests

from crawler_config import (
    PROGRESS_SPEAK_INTERVAL,
    TEXT_CRAWL_DONE,
    TEXT_CRAWL_UPDATING,
)
from dify_sync import DifyKbSyncError, sync_kb_to_dify

try:
    from dify_config import DIFY_KB_SYNC_MODE
except ImportError:
    DIFY_KB_SYNC_MODE = "append"

from kb_merger import merge_all_into_kb
from materials_sync import sync_materials_json
from spec_fetcher import crawl_all_materials


class CrawlerSession:
    """管理「开始/结束更新知识库」两阶段会话。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._active = False
        self._syncing = False
        self._pending_records = {}

    def is_active(self):
        with self._lock:
            return self._active

    def is_syncing(self):
        with self._lock:
            return self._syncing

    def start_crawl(self, project_dir=None):
        with self._lock:
            if self._syncing:
                raise RuntimeError("sync_in_progress")
            self._active = True
            self._pending_records = {}

        records = crawl_all_materials(project_dir)
        with self._lock:
            self._pending_records = records
        print(f"[crawler] 抓取完成，待同步 {len(records)} 条")
        return records

    def has_pending(self):
        with self._lock:
            return bool(self._pending_records)

    def finalize(self, project_dir=None, speak_fn=None, upload_dify=True):
        with self._lock:
            if self._syncing:
                raise RuntimeError("sync_in_progress")
            if not self._active and not self._pending_records:
                raise RuntimeError("not_started")
            self._syncing = True

        stop_event = threading.Event()
        announcer = None
        if speak_fn:
            announcer = threading.Thread(
                target=_progress_announcer,
                args=(stop_event, speak_fn, PROGRESS_SPEAK_INTERVAL),
                daemon=True,
            )
            announcer.start()
            speak_fn(TEXT_CRAWL_UPDATING)

        try:
            with self._lock:
                records = dict(self._pending_records)

            if not records:
                records = crawl_all_materials(project_dir)

            merge_all_into_kb(records, mode=DIFY_KB_SYNC_MODE)
            sync_materials_json(records)
            if upload_dify:
                try:
                    sync_kb_to_dify()
                except DifyKbSyncError as exc:
                    print(f"[crawler] Dify 知识库同步失败（本地已更新）: {exc}")
                except requests.RequestException as exc:
                    print(f"[crawler] Dify 网络错误（本地已更新）: {exc}")
        finally:
            stop_event.set()
            if announcer:
                announcer.join(timeout=2)
            with self._lock:
                self._active = False
                self._syncing = False
                self._pending_records = {}

        if speak_fn:
            speak_fn(TEXT_CRAWL_DONE)
        return records


def _progress_announcer(stop_event, speak_fn, interval):
    while not stop_event.wait(interval):
        speak_fn(TEXT_CRAWL_UPDATING)


session = CrawlerSession()


def start_knowledge_crawl(project_dir=None):
    return session.start_crawl(project_dir)


def finalize_knowledge_update(project_dir=None, speak_fn=None, upload_dify=True):
    try:
        session.finalize(
            project_dir=project_dir,
            speak_fn=speak_fn,
            upload_dify=upload_dify,
        )
    except DifyKbSyncError as exc:
        print(f"[crawler] Dify 同步失败: {exc}")
        raise


def run_knowledge_update(project_dir=None, speak_fn=None, upload_dify=True, material_ids=None):
    """抓取 → 合并知识库 → 更新 materials.json → 可选上传 Dify。"""
    project_dir = Path(project_dir) if project_dir else Path(__file__).resolve().parent.parent

    if session.is_syncing():
        raise RuntimeError("sync_in_progress")

    with session._lock:
        session._syncing = True
        session._active = True
        session._pending_records = {}

    stop_event = threading.Event()
    announcer = None
    if speak_fn:
        announcer = threading.Thread(
            target=_progress_announcer,
            args=(stop_event, speak_fn, PROGRESS_SPEAK_INTERVAL),
            daemon=True,
        )
        announcer.start()
        speak_fn(TEXT_CRAWL_UPDATING)

    records = {}
    dify_synced = False
    indexing_complete = False
    try:
        records = crawl_all_materials(project_dir, material_ids=material_ids)
        merge_all_into_kb(records, mode=DIFY_KB_SYNC_MODE)
        sync_materials_json(records)
        if upload_dify:
            try:
                sync_result = sync_kb_to_dify()
                dify_synced = True
                indexing_complete = bool(sync_result.get("indexing_complete"))
                if not indexing_complete:
                    print("[crawler] Dify 索引尚未确认完成，二次问答将延长等待")
            except DifyKbSyncError as exc:
                print(f"[crawler] Dify 知识库同步失败（本地已更新）: {exc}")
            except requests.RequestException as exc:
                print(f"[crawler] Dify 网络错误（本地已更新）: {exc}")
    finally:
        stop_event.set()
        if announcer:
            announcer.join(timeout=2)
        with session._lock:
            session._active = False
            session._syncing = False
            session._pending_records = {}

    if speak_fn:
        speak_fn(TEXT_CRAWL_DONE)
    return {
        "records": records,
        "dify_synced": dify_synced,
        "indexing_complete": indexing_complete,
    }
