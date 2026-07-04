# -*- coding: utf-8 -*-
"""
扫码报告 — 记录每次出入库/扫码操作，跟随结束时发邮件给管理员。

用法：
    from mailer import reporter

    result = stock_session.on_qr_scan(material_id, info)
    reporter.add(result)
    reporter.send_report()
    reporter.reset()
"""

from collections import defaultdict
from datetime import datetime

from .sender import send

# ─── 会话记录 ────────────────────────────────────────
_scans = []

ACTION_LABEL = {
    "inbound_ok":   "入库",
    "outbound_ok":  "出库",
    "outbound_fail":"出库(无库存)",
    "normal":       "扫码",
    "not_found":    "未找到",
}


def add(scan_result):
    if not scan_result or not scan_result.get("material_id"):
        return
    info = scan_result.get("info") or {}
    action = scan_result.get("action", "normal")
    label = ACTION_LABEL.get(action, action)
    _scans.append({
        "time": datetime.now().strftime("%H:%M:%S"),
        "material_id": scan_result["material_id"],
        "name": info.get("name", "") if info else "",
        "action": label,
        "count": info.get("count", "?") if info else "?",
    })


def reset():
    _scans.clear()


def _table_rows(items, cols):
    """拼一个表格：items 是 dict 列表，cols 是 (字段名, 标题, 宽度) 三元组列表。"""
    sep = "  "
    header = sep.join(h.ljust(w) for _, h, w in cols)
    bar = "-" * len(header)
    rows = [header, bar]
    for item in items:
        rows.append(sep.join(str(item[k]).ljust(w) for k, _, w in cols))
    return rows


def build_report_body():
    if not _scans:
        return "本次跟随未扫描任何物料。"

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total = len(_scans)
    in_count = sum(1 for s in _scans if s["action"] == "入库")
    out_count = sum(1 for s in _scans if s["action"] == "出库")
    scan_count = sum(1 for s in _scans if s["action"] == "扫码")

    lines = []
    lines.append("慧储行者 · 出入库报告")
    lines.append("=" * 40)
    lines.append(f"发送时间: {now}")
    lines.append(f"操作总数: {total} 次（入库 {in_count} 次 / 出库 {out_count} 次 / 扫码 {scan_count} 次）")

    cols = [("action", "操作", 10), ("material_id", "物料编号", 20), ("name", "物料名称", 20)]

    # ── 表1: 仅扫码 ──
    scan_items = [s for s in _scans if s["action"] == "扫码"]
    if scan_items:
        lines.append("")
        lines.append("【扫码记录】")
        lines.extend(_table_rows(scan_items, cols))

    # ── 表2: 出库/入库 ──
    stock_items = [s for s in _scans if s["action"] in ("入库", "出库", "出库(无库存)")]
    if stock_items:
        lines.append("")
        lines.append("【入库出库操作】")
        lines.extend(_table_rows(stock_items, cols))

    # ── 表3: 物料汇总 ──
    summary = defaultdict(lambda: {"name": "", "in": 0, "out": 0, "count": "?"})
    for s in _scans:
        mid = s["material_id"]
        summary[mid]["name"] = s["name"]
        summary[mid]["count"] = s["count"]
        if s["action"] == "入库":
            summary[mid]["in"] += 1
        elif s["action"] == "出库":
            summary[mid]["out"] += 1

    lines.append("")
    lines.append("【物料汇总】")
    cols2 = [("material_id", "物料编号", 20), ("name", "物料名称", 20),
             ("in", "入库次数", 10), ("out", "出库次数", 10), ("count", "剩余库存", 8)]

    items2 = [{"material_id": mid, "name": s["name"],
               "in": s["in"], "out": s["out"], "count": s["count"]}
              for mid, s in sorted(summary.items())]
    lines.extend(_table_rows(items2, cols2))

    lines.append("")
    lines.append("---")
    lines.append("慧储行者 · 自动发送")
    return "\n".join(lines)


def send_report(to=None):
    if not _scans:
        print("[报告] 无扫描记录，跳过发邮件")
        return
    body = build_report_body()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    subject = f"慧储行者 · 出入库报告 [{now}]"
    send(subject=subject, body=body, to=to)


report = send_report
