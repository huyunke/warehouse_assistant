# -*- coding: utf-8 -*-
"""已废弃：知识库更新改为问答模式自动触发，见 kb_auto_update.py。"""

import re


def parse_crawler_voice_command(text):
    return None


def try_crawler_voice(text, voice_speak_fn, project_dir=None):
    """保留接口兼容；不再通过语音指令触发爬虫。"""
    return False
