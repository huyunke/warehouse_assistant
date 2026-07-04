# -*- coding: utf-8 -*-
"""本地物料知识库：SQLite 存储与查询接口。"""

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SQLITE_PATH = BASE_DIR / "warehouse.db"
SEED_JSON_PATH = BASE_DIR / "materials.json"

TABLE_SCHEMA = """
CREATE TABLE IF NOT EXISTS materials (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    usage       TEXT,
    zone        TEXT,
    location    TEXT,
    safety      TEXT,
    count       INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT DEFAULT (datetime('now', 'localtime'))
);
"""

COLUMNS = ("id", "name", "usage", "zone", "location", "safety", "count")

# 旧版表结构中的废弃列，migrate_drop_deprecated_columns() 会移除
_DEPRECATED_COLUMNS = ("line_color", "junction")


def get_db_path(db_path=None):
    return Path(db_path) if db_path else DEFAULT_SQLITE_PATH


def _connect(db_path=None):
    path = get_db_path(db_path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _table_columns(conn):
    return {row[1] for row in conn.execute("PRAGMA table_info(materials)").fetchall()}


def migrate_drop_deprecated_columns(db_path=None):
    """升级表结构：移除已废弃的 line_color、junction 列。

    远程已有 warehouse.db 时执行一次即可，例如：
        from material_db import migrate_drop_deprecated_columns
        migrate_drop_deprecated_columns()
    """
    path = get_db_path(db_path)
    if not path.is_file():
        return False

    conn = _connect(db_path)
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='materials'"
            ).fetchall()
        }
        if "materials" not in tables:
            return False

        cols = _table_columns(conn)
        removed = [c for c in _DEPRECATED_COLUMNS if c in cols]
        if not removed:
            _ensure_count_column(conn)
            conn.commit()
            return False

        print(f"正在升级表结构，移除字段: {', '.join(removed)} ...")
        count_expr = "count" if "count" in cols else "0"
        created_at_expr = (
            "created_at" if "created_at" in cols else "datetime('now', 'localtime')"
        )

        conn.execute("BEGIN")
        conn.execute(
            """
            CREATE TABLE materials_new (
                id          TEXT PRIMARY KEY,
                name        TEXT NOT NULL,
                usage       TEXT,
                zone        TEXT,
                location    TEXT,
                safety      TEXT,
                count       INTEGER NOT NULL DEFAULT 0,
                created_at  TEXT DEFAULT (datetime('now', 'localtime'))
            )
            """
        )
        conn.execute(
            f"""
            INSERT INTO materials_new (id, name, usage, zone, location, safety, count, created_at)
            SELECT id, name, usage, zone, location, safety, {count_expr}, {created_at_expr}
            FROM materials
            """
        )
        conn.execute("DROP TABLE materials")
        conn.execute("ALTER TABLE materials_new RENAME TO materials")
        conn.commit()
        print(f"表结构升级完成 -> {path}")
        return True
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path=None):
    """创建数据表（若不存在），迁移旧结构，并确保 count 列存在。"""
    path = get_db_path(db_path)
    if path.is_file():
        migrate_drop_deprecated_columns(db_path)
    conn = _connect(db_path)
    conn.execute(TABLE_SCHEMA)
    _ensure_count_column(conn)
    conn.commit()
    conn.close()


def _ensure_count_column(conn):
    cols = _table_columns(conn)
    if "count" not in cols:
        conn.execute("ALTER TABLE materials ADD COLUMN count INTEGER NOT NULL DEFAULT 0")


def _row_to_dict(row):
    if row is None:
        return None
    return {key: row[key] for key in COLUMNS}


def import_from_json(json_path=None, db_path=None, overwrite=False):
    """从 materials.json 导入到 SQLite。overwrite=True 时覆盖已有记录。"""
    json_path = Path(json_path) if json_path else SEED_JSON_PATH
    if not json_path.exists():
        print(f"未找到种子文件: {json_path}")
        return 0

    init_db(db_path)
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    conn = _connect(db_path)
    count = 0
    for material_id, info in data.items():
        if overwrite:
            conn.execute(
                f"""
                INSERT INTO materials ({', '.join(COLUMNS)})
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name, usage=excluded.usage, zone=excluded.zone,
                    location=excluded.location, safety=excluded.safety,
                    count=excluded.count
                """,
                (
                    material_id,
                    info["name"],
                    info.get("usage", ""),
                    info.get("zone", ""),
                    info.get("location", ""),
                    info.get("safety", ""),
                    int(info.get("count", 0)),
                ),
            )
        else:
            try:
                conn.execute(
                    f"INSERT INTO materials ({', '.join(COLUMNS)}) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        material_id,
                        info["name"],
                        info.get("usage", ""),
                        info.get("zone", ""),
                        info.get("location", ""),
                        info.get("safety", ""),
                        int(info.get("count", 0)),
                    ),
                )
            except sqlite3.IntegrityError:
                continue
        count += 1
    conn.commit()
    conn.close()
    print(f"已从 {json_path.name} 导入/更新 {count} 条物料 -> {get_db_path(db_path)}")
    return count


def reload_from_json(json_path=None, db_path=None, remove_missing=False):
    """将 materials.json 同步写入数据库（覆盖同 ID 记录，插入新记录）。

    修改 materials.json 后请调用本函数；ensure_db() 仅在库为空时导入，不会每次启动同步。
    remove_missing=True 时，删除 JSON 中已不存在的物料记录。
    """
    json_path = Path(json_path) if json_path else SEED_JSON_PATH
    if not json_path.exists():
        raise FileNotFoundError(f"未找到种子文件: {json_path}")

    ensure_db(db_path)
    count = import_from_json(json_path, db_path, overwrite=True)

    if remove_missing:
        with open(json_path, encoding="utf-8") as f:
            ids = set(json.load(f).keys())
        conn = _connect(db_path)
        removed = 0
        for row in conn.execute("SELECT id FROM materials").fetchall():
            if row["id"] not in ids:
                conn.execute("DELETE FROM materials WHERE id = ?", (row["id"],))
                removed += 1
        conn.commit()
        conn.close()
        if removed:
            print(f"已删除 JSON 中不存在的 {removed} 条物料")

    return count


def ensure_db(db_path=None):
    """确保数据库存在；若为空且存在 materials.json 则自动导入。"""
    path = get_db_path(db_path)
    init_db(db_path)
    conn = _connect(db_path)
    n = conn.execute("SELECT COUNT(*) FROM materials").fetchone()[0]
    conn.close()
    if n == 0 and SEED_JSON_PATH.exists():
        import_from_json(SEED_JSON_PATH, db_path, overwrite=True)
    return path


def load_materials(db_path=None):
    """返回 {物料ID: 字段dict}，兼容旧代码。"""
    ensure_db(db_path)
    conn = _connect(db_path)
    rows = conn.execute(
        f"SELECT {', '.join(COLUMNS)} FROM materials ORDER BY id"
    ).fetchall()
    conn.close()
    return {row["id"]: _row_to_dict(row) for row in rows}


def get_material_info(material_id, db_path=None):
    """按 QR 编码查询单条物料。"""
    ensure_db(db_path)
    material_id = material_id.strip()
    conn = _connect(db_path)
    row = conn.execute(
        f"SELECT {', '.join(COLUMNS)} FROM materials WHERE id = ?",
        (material_id,),
    ).fetchone()
    conn.close()
    return _row_to_dict(row)


def list_material_ids(db_path=None):
    ensure_db(db_path)
    conn = _connect(db_path)
    rows = conn.execute("SELECT id, name FROM materials ORDER BY id").fetchall()
    conn.close()
    return [(r["id"], r["name"]) for r in rows]


def add_material(
    material_id,
    name,
    usage,
    zone,
    location,
    safety,
    count=0,
    db_path=None,
):
    ensure_db(db_path)
    conn = _connect(db_path)
    conn.execute(
        f"""
        INSERT INTO materials ({', '.join(COLUMNS)})
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name, usage=excluded.usage, zone=excluded.zone,
            location=excluded.location, safety=excluded.safety,
            count=excluded.count
        """,
        (material_id, name, usage, zone, location, safety, int(count)),
    )
    conn.commit()
    conn.close()
    print(f"✅ 已写入数据库: {material_id} - {name}")


def delete_material(material_id, db_path=None):
    ensure_db(db_path)
    conn = _connect(db_path)
    conn.execute("DELETE FROM materials WHERE id = ?", (material_id.strip(),))
    conn.commit()
    conn.close()


DETAIL_FIELDS = (
    ("id", "物料编码"),
    ("name", "物料名称"),
    ("usage", "用途说明"),
    ("zone", "应放区域"),
    ("location", "货位编号"),
    ("safety", "安全提示"),
    ("count", "库存数量"),
)


def get_material_count(material_id, db_path=None):
    info = get_material_info(material_id, db_path)
    if not info:
        return None
    return int(info.get("count", 0))


def adjust_material_count(material_id, delta, db_path=None):
    """调整库存（delta 为正入库、为负出库），返回 (ok, info, message)。"""
    ensure_db(db_path)
    material_id = material_id.strip()
    conn = _connect(db_path)
    row = conn.execute(
        f"SELECT {', '.join(COLUMNS)} FROM materials WHERE id = ?",
        (material_id,),
    ).fetchone()
    if row is None:
        conn.close()
        return False, None, "库中未找到该物料，请联系仓管登记。"

    current = int(row["count"] or 0)
    new_count = current + int(delta)
    if new_count < 0:
        conn.close()
        info = _row_to_dict(row)
        return False, info, "该物料已经无库存"

    conn.execute("UPDATE materials SET count = ? WHERE id = ?", (new_count, material_id))
    conn.commit()
    updated = conn.execute(
        f"SELECT {', '.join(COLUMNS)} FROM materials WHERE id = ?",
        (material_id,),
    ).fetchone()
    conn.close()
    info = _row_to_dict(updated)
    return True, info, ""


def stock_out(material_id, db_path=None):
    """出库减 1。"""
    return adjust_material_count(material_id, -1, db_path=db_path)


def stock_in(material_id, db_path=None):
    """入库加 1。"""
    return adjust_material_count(material_id, 1, db_path=db_path)


def format_scan_report(qr_code, info=None):
    """生成扫描报告文本：编码 + 详细信息。"""
    lines = [
        "=" * 48,
        "【一、QR 编码】",
        f"  {qr_code}",
        "",
        "【二、详细信息】",
    ]
    if info is None:
        lines.append("  ❌ 数据库中未找到该编码，请先录入")
    else:
        for key, label in DETAIL_FIELDS:
            value = info.get(key, "") or "（无）"
            lines.append(f"  {label}：{value}")
        lines.extend([
            "",
            "【三、语音播报模板】",
            f"  {make_speech_text(info)}",
            "",
            "  💡 如需引路，可说：“带我去”",
        ])
    lines.append("=" * 48)
    return "\n".join(lines)


def print_material_info(info, qr_code=None):
    """打印物料完整信息（编码 + 详细字段）。"""
    code = qr_code if qr_code is not None else (info["id"] if info else "（未知）")
    print(format_scan_report(code, info))
    sys.stdout.flush()


def print_scan_result(qr_code, info=None, scan_index=None):
    """扫描 QR 后调用：追加打印编码与完整详细信息，不覆盖旧记录。"""
    ts = datetime.now().strftime("%H:%M:%S")
    if scan_index is not None:
        print(f"\n>>> 第 {scan_index} 次扫描  {ts}")
    else:
        print(f"\n>>> 扫描时间  {ts}")
    print(format_scan_report(qr_code, info))
    sys.stdout.flush()


def make_speech_text(info):
    if info is None:
        return "库中未找到该物料，请联系仓管登记。"
    count = info.get("count")
    count_part = f"当前库存{count}件，" if count is not None else ""
    return (
        f"这是{info['name']}，"
        f"{count_part}"
        f"用于{info['usage']}，"
        f"应放在{info['zone']}{info['location']}。"
        f"注意：{info['safety']}"
    )
