#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dify 连通性测试（仅文字，不录音）。

用法:
    python dify/test_dify.py
    python dify/test_dify.py "BRG-6205-BLUE 规格"
"""

import sys

from load_project import setup_dify_paths

setup_dify_paths()

from dify_api import DifyChatError, test_connection


def main():
    question = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "仓库有几种物料"
    try:
        test_connection(question)
    except DifyChatError as exc:
        print(f"[Dify] 测试失败: {exc}")
        print("[Dify] 正在运行网络诊断…")
        from check_network import diagnose

        diagnose()
        sys.exit(1)


if __name__ == "__main__":
    main()
