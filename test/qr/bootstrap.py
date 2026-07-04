# -*- coding: utf-8 -*-
"""Notebook 启动：自动查找项目根目录，注册 qr / speech / line 到 sys.path。"""

import sys
from pathlib import Path
from types import SimpleNamespace

# bootstrap.py 位于 <项目根>/qr/ 下
_QR_DIR = Path(__file__).resolve().parent
_DEFAULT_ROOT = _QR_DIR.parent


def resolve_project_dir(start=None):
    """
    查找含 qr/material_db.py 的项目根目录。

    查找顺序：start → load_project.py 所在目录 → cwd 及父目录 → 常见固定路径
    """
    candidates = []

    if start is not None:
        candidates.append(Path(start))

    candidates.append(_DEFAULT_ROOT)
    candidates.append(Path.cwd())

    for parent in Path.cwd().resolve().parents:
        candidates.append(parent)

    candidates.extend(
        [
            Path("/home/pi/test"),
            Path.home() / "test",
            Path("/home/pi/project_demo/11.Warehouse_Assistant"),
        ]
    )

    seen = set()
    for raw in candidates:
        try:
            d = raw.resolve()
        except (OSError, RuntimeError):
            continue
        key = str(d)
        if key in seen:
            continue
        seen.add(key)

        if (d / "qr" / "material_db.py").exists():
            return d

        nested = d / "11.Warehouse_Assistant"
        if (nested / "qr" / "material_db.py").exists():
            return nested

    return Path(start or Path.cwd()).resolve()


def setup_paths(project_dir=None):
    """把 qr / speech / line 加入 sys.path，返回项目根 Path。"""
    root = resolve_project_dir(project_dir)
    for name in ("qr", "speech", "line", "listen", "stock", "crawler"):
        sub = root / name
        if sub.is_dir():
            path = str(sub)
            if path not in sys.path:
                sys.path.insert(0, path)
    return root


def get_project_paths(start=None):
    """
    Notebook 推荐入口：注册路径并返回常用目录。

    返回对象属性：
        project_dir  项目根（如 /home/pi/test）
        qr_dir       qr 模块目录
        speech_dir   speech 模块目录
        line_dir     line 模块目录
        listen_dir   listen 模块目录
        stock_dir    stock 出入库模块目录
        crawler_dir  爬虫与知识库同步模块目录
    """
    root = setup_paths(start)
    return SimpleNamespace(
        project_dir=root,
        qr_dir=root / "qr",
        speech_dir=root / "speech",
        line_dir=root / "line",
        listen_dir=root / "listen",
        stock_dir=root / "stock",
        crawler_dir=root / "crawler",
    )


def print_project_paths(paths=None, start=None):
    """打印当前解析到的项目路径（调试用）。"""
    paths = paths or get_project_paths(start)
    print(f"项目目录: {paths.project_dir}")
    print(f"  qr/     : {paths.qr_dir}")
    print(f"  speech/ : {paths.speech_dir}")
    print(f"  line/   : {paths.line_dir}")
    print(f"  listen/ : {paths.listen_dir}")
    print(f"  stock/  : {paths.stock_dir}")
    print(f"  crawler/: {paths.crawler_dir}")
    return paths
