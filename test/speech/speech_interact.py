# -*- coding: utf-8 -*-
"""
慧储行者 · 语音交互（听 → 理解 → 回应）

示例:
    from speech_interact import WarehouseVoiceAssistant

    assistant = WarehouseVoiceAssistant()
    assistant.run_once()          # 听一句、回应一句
    assistant.run_loop(max_rounds=5)
"""

import re
import sys
from pathlib import Path

_qr_dir = Path(__file__).resolve().parent.parent / "qr"
if _qr_dir.is_dir() and str(_qr_dir) not in sys.path:
    sys.path.insert(0, str(_qr_dir))

_listen_dir = Path(__file__).resolve().parent.parent / "listen"
if _listen_dir.is_dir() and str(_listen_dir) not in sys.path:
    sys.path.insert(0, str(_listen_dir))

from material_db import ensure_db, get_material_info, list_material_ids, load_materials, make_speech_text
from speech_api import WarehouseSpeaker
from speech_config import TEXT_GUIDE_PREFIX
from listen_config import TEXT_LISTEN_EMPTY, TEXT_LISTEN_PROMPT
from listen_api import listen_once

TEXT_WELCOME = "您好，我是慧储行者仓储助手，请说出您的指令。"
TEXT_HELP = (
    "您可以这样说：查询轴承、带我去A区、有哪些物料、帮助、退出。"
)
TEXT_GOODBYE = "好的，有需要再叫我。"
TEXT_UNKNOWN = "抱歉，没听懂这条指令，您可以说帮助查看示例。"
TEXT_LIST_EMPTY = "物料库目前是空的，请先录入数据。"
TEXT_GUIDE_DEMO = "引路功能演示：{detail}。完整自动引路将在循迹模块接入后启用。"
TEXT_QUERY_MISS = "没有找到相关物料，请换个说法或说有哪些物料查看列表。"


def _normalize(text):
    return re.sub(r"\s+", "", (text or "").strip())


def _strip_prefix(text, prefixes):
    for prefix in prefixes:
        if text.startswith(prefix):
            return text[len(prefix) :].strip("，,。 ")
    return text


def find_material(query):
    """按编号或名称模糊匹配物料。"""
    query = _normalize(query)
    if not query:
        return None

    info = get_material_info(query)
    if info:
        return info

    for material_id, item in load_materials().items():
        name = _normalize(item.get("name", ""))
        mid = _normalize(material_id)
        if query in name or query in mid or name in query:
            return item
    return None


def parse_command(text):
    """
    将用户语句解析为指令。

    返回 dict: {action, query, raw}
    action: help | hello | exit | list | query | guide | unknown
    """
    raw = (text or "").strip()
    norm = _normalize(raw)
    if not norm:
        return {"action": "empty", "query": "", "raw": raw}

    if any(k in norm for k in ("退出", "再见", "结束", "停止")):
        return {"action": "exit", "query": "", "raw": raw}

    if any(k in norm for k in ("帮助", "怎么用", "做什么", "指令")):
        return {"action": "help", "query": "", "raw": raw}

    if any(k in norm for k in ("你好", "您好", "在吗")):
        return {"action": "hello", "query": "", "raw": raw}

    if any(k in norm for k in ("有哪些", "物料列表", "列出物料", "全部物料")):
        return {"action": "list", "query": "", "raw": raw}

    guide_prefixes = ("带我去", "引路", "去货位", "送到")
    for prefix in guide_prefixes:
        if norm.startswith(prefix):
            return {"action": "guide", "query": norm[len(prefix) :], "raw": raw}

    query_prefixes = ("查询", "查一下", "查找", "搜索", "有没有", "查")
    for prefix in query_prefixes:
        if norm.startswith(prefix):
            return {"action": "query", "query": norm[len(prefix) :], "raw": raw}

    if "在哪" in norm or "货位" in norm:
        return {"action": "query", "query": norm, "raw": raw}

    return {"action": "unknown", "query": norm, "raw": raw}


def build_reply(cmd):
    """根据解析结果生成回应文字（不播报）。"""
    action = cmd.get("action")

    if action == "empty":
        return TEXT_LISTEN_EMPTY

    if action == "exit":
        return TEXT_GOODBYE

    if action == "help":
        return TEXT_HELP

    if action == "hello":
        return TEXT_WELCOME

    if action == "list":
        items = list_material_ids()
        if not items:
            return TEXT_LIST_EMPTY
        names = [f"{name}" for _, name in items[:5]]
        suffix = "等" if len(items) > 5 else ""
        return f"库中共有{len(items)}种物料，例如：{'、'.join(names)}{suffix}。"

    if action == "query":
        info = find_material(cmd.get("query", ""))
        if info:
            return make_speech_text(info)
        return TEXT_QUERY_MISS

    if action == "guide":
        query = cmd.get("query", "")
        info = find_material(query) if query else None
        if info:
            zone = info.get("zone", "")
            location = info.get("location", "")
            detail = f"{TEXT_GUIDE_PREFIX}{zone}{location}"
            return TEXT_GUIDE_DEMO.format(detail=detail)
        if query:
            return TEXT_GUIDE_DEMO.format(detail=f"{TEXT_GUIDE_PREFIX}{query}")
        return "请告诉我要带您去哪个物料或货位。"

    return TEXT_UNKNOWN


class WarehouseVoiceAssistant:
    """语音交互助手：麦克风听指令 → 规则理解 → TTS 回应。"""

    def __init__(self, speaker=None, listen_sec=4.0, asr_backend="auto"):
        ensure_db()
        self.speaker = speaker or WarehouseSpeaker(backend="yahboom")
        self.listen_sec = listen_sec
        self.asr_backend = asr_backend

    def listen(self):
        print(TEXT_LISTEN_PROMPT)
        sys.stdout.flush()
        text = listen_once(duration_sec=self.listen_sec, backend=self.asr_backend)
        if text:
            print(f"[语音识别] {text}")
        else:
            print(f"[语音识别] {TEXT_LISTEN_EMPTY}")
        sys.stdout.flush()
        return text

    def respond_text(self, user_text):
        cmd = parse_command(user_text)
        print(f"[指令解析] action={cmd['action']}, query={cmd.get('query', '')}")
        sys.stdout.flush()
        reply = build_reply(cmd)
        return reply, cmd

    def respond_once(self, user_text):
        reply, _cmd = self.respond_text(user_text)
        self.speaker.speak(reply)
        return reply

    def run_once(self):
        """听一句 → 回应一句。"""
        user_text = self.listen()
        return self.respond_once(user_text)

    def run_loop(self, max_rounds=None):
        """连续多轮语音交互，说「退出」结束。"""
        self.speaker.speak(TEXT_WELCOME)
        round_no = 0
        while max_rounds is None or round_no < max_rounds:
            round_no += 1
            print(f"\n===== 第 {round_no} 轮 =====")
            user_text = self.listen()
            reply, cmd = self.respond_text(user_text)
            self.speaker.speak(reply)
            if cmd.get("action") == "exit":
                break
        print("语音交互结束")
