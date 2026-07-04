# -*- coding: utf-8 -*-
"""出入库模块配置。"""

MODE_IDLE = "idle"
MODE_OUTBOUND = "outbound"
MODE_INBOUND = "inbound"

TEXT_OUTBOUND_START = "开始出库"
TEXT_OUTBOUND_END = "出库结束"
TEXT_INBOUND_START = "开始入库"
TEXT_INBOUND_END = "入库结束"
TEXT_NO_STOCK = "该物料已经无库存"
TEXT_NOT_FOUND = "库中未找到该物料，请联系仓管登记。"
TEXT_VOICE_HELP = "可说：小麦出库、小麦入库；双手举起结束出入库。"


def make_stock_scan_reply(material_id, mode):
    """出入库扫码播报：物料编号 + 出/入库。"""
    material_id = (material_id or "").strip()
    if mode == MODE_OUTBOUND:
        return f"{material_id}出库"
    if mode == MODE_INBOUND:
        return f"{material_id}入库"
    return material_id

STOCK_VOICE_COMMANDS = [
    {"action": "start_outbound", "phrases": ("小麦出库",), "reply": TEXT_OUTBOUND_START},
    {"action": "start_inbound", "phrases": ("小麦入库",), "reply": TEXT_INBOUND_START},
]
