# -*- coding: utf-8 -*-
"""从公开数据源抓取物料规格。"""

import json
import sys
from pathlib import Path

import requests

_crawler_dir = Path(__file__).resolve().parent
if str(_crawler_dir) not in sys.path:
    sys.path.insert(0, str(_crawler_dir))

_qr_dir = _crawler_dir.parent / "qr"
if _qr_dir.is_dir() and str(_qr_dir) not in sys.path:
    sys.path.insert(0, str(_qr_dir))

from material_db import load_materials

from crawler_config import (
    CRAWL_RETRY,
    LOCAL_PRESERVE_FIELDS,
    MATERIAL_FIELDS,
    PUBLIC_SPECS_PATH,
    REQUEST_TIMEOUT,
    SOURCE_URLS,
)
import crawler_config
from sources import describe_sources, fetch_with_supplement


def _load_local_specs():
    if not PUBLIC_SPECS_PATH.is_file():
        return {}
    with open(PUBLIC_SPECS_PATH, encoding="utf-8") as f:
        return json.load(f)


def _normalize_record(raw, existing=None):
    """将原始数据规范为 materials.json 字段 + spec_table。"""
    existing = existing or {}
    record = {}
    for key in MATERIAL_FIELDS:
        if key in raw and raw[key] not in (None, ""):
            record[key] = raw[key]
        elif key in existing:
            record[key] = existing[key]
        elif key == "count":
            record[key] = 0
        else:
            record[key] = ""

    if "count" in record:
        record["count"] = int(record["count"])

    spec_table = raw.get("spec_table") or []
    if isinstance(spec_table, dict):
        spec_table = list(spec_table.items())
    cleaned_table = []
    for row in spec_table:
        if isinstance(row, (list, tuple)) and len(row) >= 2:
            cleaned_table.append((str(row[0]).strip(), str(row[1]).strip()))
    record["spec_table"] = cleaned_table
    return record


def _fetch_json_url(url):
    resp = requests.get(url, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def _log_source(material_id):
    info = describe_sources(material_id)
    print(
        f"[crawler] 数据源: {info.get('primary')} "
        f"+ {info.get('supplement') or '无补充'}"
    )


def fetch_material_from_source(material_id, existing=None):
    """
    抓取单个物料，优先级：
      1. 国标/行业标准公开参数（gb_standards）
      2. 维基百科 REST 补充用途（可选）
      3. 远程 JSON（SOURCE_URLS）
      4. 本地 public_specs.json 兜底
    """
    existing = existing or {}
    raw = fetch_with_supplement(
        material_id, enable_wiki=crawler_config.ENABLE_WIKIPEDIA
    ) or {}

    if raw:
        _log_source(material_id)
    else:
        local_specs = _load_local_specs()
        raw = dict(local_specs.get(material_id, {}))
        if raw:
            print(f"[crawler] {material_id} 使用本地兜底: public_specs.json")

    url = (SOURCE_URLS.get(material_id) or "").strip()
    if url:
        last_error = None
        for _ in range(CRAWL_RETRY):
            try:
                remote = _fetch_json_url(url)
                if isinstance(remote, dict):
                    raw.update(remote)
                    print(f"[crawler] {material_id} 已合并远程 JSON")
                break
            except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
                last_error = exc
        else:
            print(f"[crawler] {material_id} 远程 JSON 失败: {last_error}")

    if not raw:
        print(f"[crawler] {material_id} 无可用公开规格，跳过")
        return None

    record = _normalize_record(raw, existing)
    for key in LOCAL_PRESERVE_FIELDS:
        if key in existing:
            record[key] = existing[key]
    return record


def crawl_all_materials(project_dir=None, material_ids=None):
    """抓取物料，返回 {material_id: record}。material_ids 为 None 时抓取全部。"""
    project_dir = Path(project_dir) if project_dir else Path(__file__).resolve().parent.parent
    qr_dir = project_dir / "qr"
    if str(qr_dir) not in sys.path:
        sys.path.insert(0, str(qr_dir))

    existing_map = load_materials()
    if material_ids is not None:
        ids = set(material_ids)
        existing_map = {k: v for k, v in existing_map.items() if k in ids}

    results = {}
    for material_id, existing in existing_map.items():
        record = fetch_material_from_source(material_id, existing)
        if record:
            results[material_id] = record
            print(f"[crawler] 已抓取: {material_id} - {record.get('name', '')}")
    return results


def list_selected_sources():
    """返回当前为各物料选定的数据源说明。"""
    return {mid: describe_sources(mid) for mid in (
        "BRG-6205-BLUE", "SEAL-001", "PIPE-SS-002", "NUT-M8-304", "VALVE-SOL-003"
    )}
