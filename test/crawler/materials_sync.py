# -*- coding: utf-8 -*-
"""将爬取结果写入 materials.json 并同步 SQLite。"""

import json
import sys
from pathlib import Path

_qr_dir = Path(__file__).resolve().parent.parent / "qr"
if _qr_dir.is_dir() and str(_qr_dir) not in sys.path:
    sys.path.insert(0, str(_qr_dir))

from material_db import reload_from_json

from crawler_config import LOCAL_PRESERVE_FIELDS, MATERIAL_FIELDS, MATERIALS_JSON_PATH


def _load_json(json_path):
    json_path = Path(json_path)
    if not json_path.is_file():
        return {}
    with open(json_path, encoding="utf-8") as f:
        return json.load(f)


def _save_json(data, json_path):
    json_path = Path(json_path)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def sync_materials_json(records, json_path=None):
    """合并爬取记录到 materials.json 并 reload 数据库。"""
    json_path = Path(json_path) if json_path else MATERIALS_JSON_PATH
    current = _load_json(json_path)
    updated = 0

    for material_id, record in records.items():
        base = dict(current.get(material_id, {}))
        merged = {}
        for key in MATERIAL_FIELDS:
            if key in LOCAL_PRESERVE_FIELDS and key in base:
                merged[key] = base[key]
            elif key in record and record[key] not in (None, ""):
                merged[key] = record[key]
            elif key in base:
                merged[key] = base[key]
            elif key == "count":
                merged[key] = 0
            else:
                merged[key] = ""
        if "count" in merged:
            merged["count"] = int(merged["count"])
        current[material_id] = merged
        updated += 1

    _save_json(current, json_path)
    reload_from_json(json_path=json_path, remove_missing=False)
    print(f"[crawler] materials.json 已更新 {updated} 条 -> {json_path.name}")
    return updated
