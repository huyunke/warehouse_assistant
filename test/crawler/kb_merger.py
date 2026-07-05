# -*- coding: utf-8 -*-
"""将爬取规格追加到物料知识库 Markdown 末尾（不覆盖已有章节）。"""

import re
from datetime import date, datetime
from pathlib import Path

from crawler_config import KB_PATH

APPEND_SECTION_TITLE = "## 公开规格更新记录"


def _format_spec_table(spec_table):
    lines = ["| 参数 | 数值 |", "|------|------|"]
    for param, value in spec_table:
        lines.append(f"| {param} | {value} |")
    return "\n".join(lines)


def _format_rag_plain_summary(material_id, record):
    """纯文本摘要，便于 Dify 分段检索（表格内容检索命中率较低）。"""
    name = record.get("name") or material_id
    chunks = [f"物料编号{material_id}", name, "公开规格更新记录"]
    for param, value in record.get("spec_table") or []:
        chunks.append(f"{param}为{value}")
    return "。".join(chunks) + "。"


def _format_material_append_block(material_id, record, stamp):
    name = record.get("name") or material_id
    lines = [
        f"### {stamp} — {material_id} — {name}",
        "",
        _format_rag_plain_summary(material_id, record),
        "",
    ]
    usage = (record.get("usage") or "").strip()
    if usage:
        lines.extend([f"**用途**：{usage}", ""])

    spec_table = record.get("spec_table") or []
    if spec_table:
        lines.append("**详细规格**")
        lines.append("")
        lines.append(_format_spec_table(spec_table))
        lines.append("")

    safety = (record.get("safety") or "").strip()
    if safety:
        lines.extend([f"**安全提示**：{safety}", ""])

    lines.append("---")
    lines.append("")
    return "\n".join(lines)


def append_crawl_to_kb(records, kb_path=None):
    """
    在知识库 Markdown 末尾追加爬取结果，不修改已有 ## 物料 章节。
    返回追加的物料数量。
    """
    kb_path = Path(kb_path) if kb_path else KB_PATH
    if not kb_path.is_file():
        raise FileNotFoundError(f"未找到知识库文件: {kb_path}")
    if not records:
        return 0

    content = kb_path.read_text(encoding="utf-8")
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    if APPEND_SECTION_TITLE not in content:
        content = content.rstrip() + f"\n\n---\n\n{APPEND_SECTION_TITLE}\n\n"
        content += f"*以下内容由爬虫自动追加，不覆盖上文已有内容。*\n\n"

    for material_id, record in records.items():
        content += _format_material_append_block(material_id, record, stamp)

    today = date.today().isoformat()
    footer_pattern = re.compile(
        r"\*文档生成日期：[^|]+\| 共收录 \d+ 类物料.*?\*",
        re.DOTALL,
    )
    new_footer = (
        f"*文档生成日期：{today} | 共收录物料条目含公开规格追加记录，"
        f"上文正文保持不变。*"
    )
    if footer_pattern.search(content):
        content = footer_pattern.sub(new_footer, content)
    else:
        content = content.rstrip() + f"\n\n{new_footer}\n"

    kb_path.write_text(content, encoding="utf-8")
    print(f"[crawler] 已在 {kb_path.name} 末尾追加 {len(records)} 条公开规格")
    return len(records)


# --- 兼容旧逻辑：按章节合并（会更新 ### 详细规格 表格）---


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
    """（replace 模式）合并单个物料规格到对应章节。"""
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


def merge_all_into_kb(records, kb_path=None, mode="append"):
    """
    写入本地知识库。

    mode=append（默认）：在文件末尾追加，不覆盖已有章节。
    mode=replace：在原 ## 物料ID 章节内更新规格表。
    """
    if mode == "replace":
        kb_path = Path(kb_path) if kb_path else KB_PATH
        merged = 0
        for material_id, record in records.items():
            if merge_material_into_kb(material_id, record, kb_path):
                merged += 1
        print(f"[crawler] 知识库已合并 {merged} 个物料章节 -> {kb_path.name}")
        return merged
    return append_crawl_to_kb(records, kb_path)
