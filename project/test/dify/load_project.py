# -*- coding: utf-8 -*-
"""
注册 dify / speech / listen 模块路径。

用法:
    from load_project import setup_dify_paths
    setup_dify_paths()
"""

import sys
from pathlib import Path

_DIFY_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _DIFY_DIR.parent
_QR_DIR = _PROJECT_ROOT / "qr"


def setup_dify_paths(start=None):
    """把 qr / speech / listen / dify 加入 sys.path，返回项目根目录。"""
    if _QR_DIR.is_dir() and str(_QR_DIR) not in sys.path:
        sys.path.insert(0, str(_QR_DIR))

    try:
        from bootstrap import setup_paths

        root = setup_paths(start or _PROJECT_ROOT)
    except ImportError:
        root = _PROJECT_ROOT
        for name in ("speech", "listen"):
            sub = root / name
            if sub.is_dir():
                path = str(sub)
                if path not in sys.path:
                    sys.path.insert(0, path)

    dify_path = str(_DIFY_DIR)
    if dify_path not in sys.path:
        sys.path.insert(0, dify_path)

    return root
