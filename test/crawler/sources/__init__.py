# -*- coding: utf-8 -*-
"""公开规格数据源注册表。"""

from sources.gb_standards import fetch_from_standard, get_source_info
from sources.wikipedia import enrich_usage

# 已选定的数据源策略（按物料）
#   主数据源：国标/行业标准公开尺寸（gb_standards，离线可用）
#   补充来源：维基百科 REST API（用途说明，需网络）
#   兜底：crawler/data/public_specs.json
MATERIAL_SOURCE_PLAN = {
    "BRG-6205-BLUE": {
        "primary": "GB/T 276-2015",
        "supplement": "维基百科·深沟球轴承",
    },
    "SEAL-001": {
        "primary": "HG/T 20606-2009",
        "supplement": "维基百科·垫片",
    },
    "PIPE-SS-002": {
        "primary": "GB/T 14976-2012",
        "supplement": "维基百科·无缝钢管",
    },
    "NUT-M8-304": {
        "primary": "GB/T 6170-2015",
        "supplement": "维基百科·螺母",
    },
    "VALVE-SOL-003": {
        "primary": "ISO 5599-1",
        "supplement": "维基百科·电磁阀",
    },
}


def fetch_primary(material_id):
    return fetch_from_standard(material_id)


def fetch_with_supplement(material_id, enable_wiki=True):
    """主数据源 + 维基百科补充。"""
    data = fetch_from_standard(material_id)
    if not data:
        return None

    if enable_wiki and data.get("wiki_title"):
        data["usage"] = enrich_usage(data.get("usage", ""), data["wiki_title"])
    return data


def describe_sources(material_id):
    plan = MATERIAL_SOURCE_PLAN.get(material_id, {})
    info = get_source_info(material_id) or {}
    return {
        "material_id": material_id,
        "primary": plan.get("primary") or info.get("standard", ""),
        "supplement": plan.get("supplement", ""),
        "standard_name": info.get("standard_name", ""),
    }
