# -*- coding: utf-8 -*-
"""
物料公开规格爬取 Demo

在 PC 上快速验证爬虫，无需语音、Dify 或树莓派。

用法（在 test/ 目录下）:
    python crawler/demo_crawl.py
    python crawler/demo_crawl.py BRG-6205-BLUE
    python crawler/demo_crawl.py --no-wiki
    python crawler/demo_crawl.py --save
    python crawler/demo_crawl.py --save --apply   # 写入 materials.json 与知识库 md（不上传 Dify）
"""

import argparse
import json
import sys
from pathlib import Path

CRAWLER_DIR = Path(__file__).resolve().parent
TEST_DIR = CRAWLER_DIR.parent
sys.path.insert(0, str(CRAWLER_DIR))
sys.path.insert(0, str(TEST_DIR / "qr"))

import crawler_config
from kb_merger import merge_all_into_kb
from materials_sync import sync_materials_json
from spec_fetcher import crawl_all_materials, fetch_material_from_source, list_selected_sources
from material_db import load_materials

DEMO_OUTPUT = CRAWLER_DIR / "data" / "demo_crawl_output.json"


def _print_divider(title=""):
    width = 56
    if title:
        print(f"\n{'─' * 3} {title} {'─' * (width - len(title) - 5)}")
    else:
        print("─" * width)


def _print_record(material_id, record):
    _print_divider(material_id)
    print(f"  名称   : {record.get('name', '')}")
    print(f"  用途   : {record.get('usage', '')}")
    print(f"  区域   : {record.get('zone', '')}  货位: {record.get('location', '')}")
    print(f"  库存   : {record.get('count', 0)}  （本地保留，爬虫不修改）")
    print(f"  安全   : {record.get('safety', '')}")
    spec_table = record.get("spec_table") or []
    if spec_table:
        print("  公开规格:")
        for param, value in spec_table:
            print(f"    · {param}: {value}")


def _print_sources():
    _print_divider("已选数据源")
    for mid, info in list_selected_sources().items():
        print(f"  {mid}")
        print(f"    主数据源: {info.get('primary', '')}")
        print(f"    补充来源: {info.get('supplement') or '无'}")


def _save_demo_json(records, path):
    export = {}
    for mid, rec in records.items():
        item = {k: rec[k] for k in crawler_config.MATERIAL_FIELDS if k in rec}
        item["spec_table"] = [list(row) for row in rec.get("spec_table", [])]
        export[mid] = item
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(export, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"\n[demo] 结果已保存 -> {path}")


def run_demo(material_id=None, enable_wiki=True, save=False, apply=False):
    crawler_config.ENABLE_WIKIPEDIA = enable_wiki

    print("=" * 56)
    print("  慧储行者 · 物料公开规格爬取 Demo")
    print("=" * 56)
    print(f"  项目目录 : {TEST_DIR}")
    print(f"  维基补充 : {'开' if enable_wiki else '关（仅国标/行业标准）'}")

    _print_sources()

    existing = load_materials()
    print(f"\n[demo] 本地物料库共 {len(existing)} 条")

    if material_id:
        material_id = material_id.strip()
        if material_id not in existing:
            print(f"[demo] 错误: 库中无此物料 ID -> {material_id}")
            print(f"[demo] 可用 ID: {', '.join(existing.keys())}")
            return 1
        records = {
            material_id: fetch_material_from_source(material_id, existing[material_id])
        }
        if not records[material_id]:
            print("[demo] 抓取失败")
            return 1
    else:
        records = crawl_all_materials(TEST_DIR)

    _print_divider(f"抓取结果（{len(records)} 条）")
    for mid, rec in records.items():
        _print_record(mid, rec)

    if save:
        _save_demo_json(records, DEMO_OUTPUT)

    if apply:
        print("\n[demo] 正在写入 materials.json 与知识库 Markdown（不上传 Dify）...")
        merge_all_into_kb(records)
        sync_materials_json(records)
        print("[demo] 本地文件已更新")

    _print_divider("完成")
    print("  问答模式下知识库未命中时会自动爬取更新")
    return 0


def main():
    parser = argparse.ArgumentParser(description="物料公开规格爬取 Demo")
    parser.add_argument(
        "material_id",
        nargs="?",
        help="指定物料 ID，如 BRG-6205-BLUE；省略则抓取全部",
    )
    parser.add_argument(
        "--no-wiki",
        action="store_true",
        help="关闭维基百科补充（离线演示）",
    )
    parser.add_argument(
        "--save",
        action="store_true",
        help=f"保存结果到 {DEMO_OUTPUT.name}",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="写入 materials.json 与知识库 md（不上传 Dify）",
    )
    args = parser.parse_args()
    return run_demo(
        material_id=args.material_id,
        enable_wiki=not args.no_wiki,
        save=args.save,
        apply=args.apply,
    )


if __name__ == "__main__":
    sys.exit(main())
