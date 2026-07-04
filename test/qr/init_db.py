# -*- coding: utf-8 -*-
"""
初始化 SQLite 数据库 warehouse.db

用法:
    python init_db.py             # 建表；库为空时从 materials.json 导入
    python init_db.py --force     # 用 materials.json 同步到数据库（同 reload_from_json）
    python init_db.py --migrate   # 升级表结构（移除 line_color、junction）
"""

import argparse

from material_db import (
    ensure_db,
    get_db_path,
    list_material_ids,
    migrate_drop_deprecated_columns,
    reload_from_json,
    SEED_JSON_PATH,
)


def main():
    parser = argparse.ArgumentParser(description="初始化慧储行者物料数据库")
    parser.add_argument("--force", action="store_true", help="用 materials.json 强制同步到数据库")
    parser.add_argument(
        "--migrate", action="store_true", help="升级表结构，移除 line_color、junction 字段"
    )
    args = parser.parse_args()

    if args.migrate:
        migrate_drop_deprecated_columns()
    ensure_db()
    if args.force and SEED_JSON_PATH.exists():
        reload_from_json()

    db_path = get_db_path()
    items = list_material_ids()
    print(f"\n数据库: {db_path}")
    print(f"当前共 {len(items)} 条物料:")
    for mid, name in items:
        print(f"  - {mid}: {name}")


if __name__ == "__main__":
    main()
