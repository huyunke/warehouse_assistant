# -*- coding: utf-8 -*-
"""
Notebook 统一入口（与本文件同目录运行即可，无需手写路径）

用法:
    from load_project import load_project

    paths = load_project()
    print(paths.project_dir)   # 自动解析，如 /home/pi/test
"""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
_QR_DIR = _ROOT / "qr"

if _QR_DIR.is_dir() and str(_QR_DIR) not in sys.path:
    sys.path.insert(0, str(_QR_DIR))

from bootstrap import get_project_paths, print_project_paths  # noqa: E402


def load_project(start=None):
    """自动解析项目路径并注册模块，返回 paths（含 project_dir / qr_dir 等）。"""
    return get_project_paths(start)


__all__ = ["load_project", "print_project_paths", "get_project_paths"]
