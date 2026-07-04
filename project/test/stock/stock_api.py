# -*- coding: utf-8 -*-
"""
出入库 API

示例:
    from stock_api import StockSession

    session = StockSession()
    session.start_outbound()
    result = session.on_qr_scan(material_id, info)
    print(result["reply"])
"""

import re
import sys
from pathlib import Path

_qr_dir = Path(__file__).resolve().parent.parent / "qr"
if _qr_dir.is_dir() and str(_qr_dir) not in sys.path:
    sys.path.insert(0, str(_qr_dir))

from material_db import get_material_info, make_speech_text, stock_in, stock_out
from stock_config import (
    MODE_IDLE,
    MODE_INBOUND,
    MODE_OUTBOUND,
    STOCK_VOICE_COMMANDS,
    TEXT_INBOUND_END,
    TEXT_INBOUND_START,
    TEXT_NO_STOCK,
    TEXT_NOT_FOUND,
    TEXT_OUTBOUND_END,
    TEXT_OUTBOUND_START,
    TEXT_VOICE_HELP,
    make_stock_scan_reply,
)


def _normalize(text):
    return re.sub(r"\s+", "", (text or "").strip())


def parse_stock_voice_command(text):
    """解析出入库语音指令（长短语优先，避免「结束出库」被识别成「出库」）。"""
    norm = _normalize(text)
    if not norm:
        return {"action": "empty", "raw": text or ""}
    if any(k in norm for k in ("帮助", "怎么用")):
        return {"action": "help", "raw": text or ""}

    rules = []
    for item in STOCK_VOICE_COMMANDS:
        for phrase in item["phrases"]:
            rules.append((phrase, item))
    rules.sort(key=lambda x: len(x[0]), reverse=True)

    for phrase, item in rules:
        if norm == phrase or phrase in norm:
            return {"action": item["action"], "raw": text or "", "item": item}

    return {"action": "unknown", "raw": text or ""}


def build_voice_reply(cmd):
    action = cmd.get("action")
    if action == "help":
        return TEXT_VOICE_HELP
    if action == "unknown":
        return TEXT_VOICE_HELP
    item = cmd.get("item")
    return item["reply"] if item else TEXT_VOICE_HELP


class StockSession:
    """出入库会话：管理模式，并处理 QR 扫描结果。"""

    def __init__(self):
        self.mode = MODE_IDLE

    @property
    def mode_label(self):
        return {
            MODE_IDLE: "正常",
            MODE_OUTBOUND: "出库中",
            MODE_INBOUND: "入库中",
        }.get(self.mode, self.mode)

    def start_outbound(self):
        self.mode = MODE_OUTBOUND
        return TEXT_OUTBOUND_START

    def end_outbound(self):
        self.mode = MODE_IDLE
        return TEXT_OUTBOUND_END

    def start_inbound(self):
        self.mode = MODE_INBOUND
        return TEXT_INBOUND_START

    def end_inbound(self):
        self.mode = MODE_IDLE
        return TEXT_INBOUND_END

    def apply_voice_command(self, text):
        """处理语音文本，返回 (reply, changed_mode)。"""
        cmd = parse_stock_voice_command(text)
        action = cmd.get("action")

        if action == "start_outbound":
            return self.start_outbound(), True
        if action == "end_outbound":
            return self.end_outbound(), True
        if action == "start_inbound":
            return self.start_inbound(), True
        if action == "end_inbound":
            return self.end_inbound(), True

        return build_voice_reply(cmd), False

    def on_qr_scan(self, material_id, info=None):
        """
        处理一次 QR 扫描。

        返回 dict:
            mode, action, material_id, info, reply, ok
        """
        material_id = (material_id or "").strip()
        if info is None and material_id:
            info = get_material_info(material_id)

        if self.mode == MODE_IDLE:
            reply = make_speech_text(info) if info else TEXT_NOT_FOUND
            return {
                "mode": self.mode,
                "action": "normal",
                "material_id": material_id,
                "info": info,
                "reply": reply,
                "ok": info is not None,
            }

        if not info:
            return {
                "mode": self.mode,
                "action": "not_found",
                "material_id": material_id,
                "info": None,
                "reply": TEXT_NOT_FOUND,
                "ok": False,
            }

        if self.mode == MODE_OUTBOUND:
            ok, updated, _msg = stock_out(material_id)
            if not ok:
                return {
                    "mode": self.mode,
                    "action": "outbound_fail",
                    "material_id": material_id,
                    "info": updated,
                    "reply": TEXT_NO_STOCK,
                    "ok": False,
                }
            reply = make_stock_scan_reply(material_id, MODE_OUTBOUND)
            return {
                "mode": self.mode,
                "action": "outbound_ok",
                "material_id": material_id,
                "info": updated,
                "reply": reply,
                "ok": True,
            }

        if self.mode == MODE_INBOUND:
            ok, updated, _msg = stock_in(material_id)
            reply = make_stock_scan_reply(material_id, MODE_INBOUND)
            return {
                "mode": self.mode,
                "action": "inbound_ok",
                "material_id": material_id,
                "info": updated,
                "reply": reply,
                "ok": ok,
            }

        reply = make_speech_text(info)
        return {
            "mode": self.mode,
            "action": "normal",
            "material_id": material_id,
            "info": info,
            "reply": reply,
            "ok": True,
        }
