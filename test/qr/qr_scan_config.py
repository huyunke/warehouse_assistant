# -*- coding: utf-8 -*-
"""QR 扫描模式语音配置。"""

import re

TEXT_QR_SCAN_START = "开始扫描"
TEXT_QR_SCAN_END = "扫描结束"
TEXT_QR_SCAN_ALREADY = "已经在扫描模式中"
TEXT_QR_SCAN_NEED_FOLLOW = "请先开启小车跟随，再说开始扫描。"
TEXT_QR_SCAN_BUSY_STOCK = "请先双手举起结束出入库，再说开始扫描。"
TEXT_QR_SCAN_BUSY_DIFY = "请先说小麦再见退出问答，再说开始扫描。"

QR_SCAN_START_PHRASES = ("开始扫描",)


def _normalize(text):
    return re.sub(r"\s+", "", (text or "").strip())


def parse_qr_scan_voice_command(text):
    """解析 QR 扫描模式语音指令（进入：开始扫描；结束请双手举起）。"""
    norm = _normalize(text)
    if not norm:
        return {"action": "empty", "raw": text or ""}
    for phrase in QR_SCAN_START_PHRASES:
        if norm == phrase or phrase in norm:
            return {
                "action": "start_qr_scan",
                "raw": text or "",
                "reply": TEXT_QR_SCAN_START,
            }
    return {"action": "unknown", "raw": text or ""}
