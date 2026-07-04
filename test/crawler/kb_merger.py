# -*- coding: utf-8 -*-
"""将爬取规格合并进物料知识库 Markdown 的 ## 物料ID 章节。"""

import re
from datetime import date
from pathlib import Path

from crawler_config import KB_PATH


def _format_spec_table(spec_table):
    lines = ["| 参数 | 数值 |", "|------|------|"]
    for param, value in spec_table:
        lines.append(f"| {param} | {value} |")
    return "\n".join(lines)


def _section_pattern(material_id):
    return re.compile(
        rf"(##\s+{re.escape(material_id)}\s*[^\n]*\n)(.*?)(?=\n##\s|\Z)",
        re.DOTALL,
    )


def _replace_spec_table(section_body, spec_table):
    table_md = _format_spec_table(spec_table)
    spec_header = "### 详细规格"
    if spec_header not in section_body:
        return section_body + f"\n\n{spec_header}\n\n{table_md}\n"

    pattern = re.compile(
        rf"({re.escape(spec_header)}\s*\n\n)\| 参数 \| 数值 \|\n\|------\|------\|\n.*?(?=\n\n### |\n\n---|\Z)",
        re.DOTALL,
    )
    if pattern.search(section_body):
        return pattern.sub(rf"\1{table_md}", section_body, count=1)

    insert_at = section_body.find(spec_header)
    if insert_at == -1:
        return section_body
    before = section_body[:insert_at]
    after = section_body[insert_at + len(spec_header) :]
    return f"{before}{spec_header}\n\n{table_md}{after}"


def _update_overview_usage(section_body, usage):
    if not usage:
        return section_body
    overview_pattern = re.compile(r"(### 概述\s*\n\n)(.*?)(?=\n\n### )", re.DOTALL)
    match = overview_pattern.search(section_body)
    if not match:
        return section_body
    text = match.group(2).strip()
    if usage in text:
        return section_body
    new_overview = f"{match.group(1)}{text}\n\n公开用途参考：{usage}"
    return section_body[: match.start()] + new_overview + section_body[match.end() :]


def merge_material_into_kb(material_id, record, kb_path=None):
    """合并单个物料规格到知识库文件，返回是否成功。"""
    kb_path = Path(kb_path) if kb_path else KB_PATH
    if not kb_path.is_file():
        raise FileNotFoundError(f"未找到知识库文件: {kb_path}")

    content = kb_path.read_text(encoding="utf-8")
    pattern = _section_pattern(material_id)
    match = pattern.search(content)
    if not match:
        print(f"[crawler] 知识库中未找到章节 ## {material_id}，跳过")
        return False

    section_header = match.group(1)
    section_body = match.group(2)
    spec_table = record.get("spec_table") or []
    if spec_table:
        section_body = _replace_spec_table(section_body, spec_table)
    section_body = _update_overview_usage(section_body, record.get("usage", ""))
    new_section = section_header + section_body
    content = content[: match.start()] + new_section + content[match.end() :]
    kb_path.write_text(content, encoding="utf-8")
    return True


def merge_all_into_kb(records, kb_path=None):
    """批量合并并更新文档日期。"""
    kb_path = Path(kb_path) if kb_path else KB_PATH
    merged = 0
    for material_id, record in records.items():
        if merge_material_into_kb(material_id, record, kb_path):
            merged += 1

    content = kb_path.read_text(encoding="utf-8")
    today = date.today().isoformat()
    footer_pattern = re.compile(
        r"\*文档生成日期：[^|]+\| 共收录 \d+ 类物料.*?\*",
        re.DOTALL,
    )
    new_footer = (
        f"*文档生成日期：{today} | 共收录 {len(records)} 类物料，"
        f"每类包含规格参数、装配维护、故障排查等完整技术内容。*"
    )
    if footer_pattern.search(content):
        content = footer_pattern.sub(new_footer, content)
    else:
        content = content.rstrip() + f"\n\n---\n\n{new_footer}\n"
    kb_path.write_text(content, encoding="utf-8")
    print(f"[crawler] 知识库已合并 {merged} 个物料章节 -> {kb_path.name}")
    return merged
