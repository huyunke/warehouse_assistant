#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小车端启动 Dify RAG 语音助手。

用法（在项目根目录）:
    python dify/run.py

或在 dify 目录:
    python run.py
"""

from load_project import setup_dify_paths

setup_dify_paths()

from dify_assistant import DifyVoiceAssistant


def main():
    assistant = DifyVoiceAssistant()
    assistant.run_loop()


if __name__ == "__main__":
    main()
