# -*- coding: utf-8 -*-
"""
从 SQLite 数据库读取物料，批量生成 QR 标签（含打印版）。

输出目录 qr_labels/:
  - {ID}.png           纯 QR（扫描用）
  - {ID}_label.png     打印贴纸（QR + 名称 + 编码 + 货位）
  - print_sheet_A4.png  A4 一页汇总（可直接打印后裁剪）

用法:
    pip install qrcode[pil]
    python generate_qr.py
"""

import sys
from pathlib import Path

from material_db import ensure_db, load_materials

try:
    import qrcode
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("请先安装: pip install qrcode[pil]")
    sys.exit(1)

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "qr_labels"

# 单个打印标签尺寸（像素，约 4×5 cm @ 300dpi 可再调大）
LABEL_W = 480
LABEL_H = 620
QR_SIZE = 340
MARGIN = 24


def _get_font(size, bold=False):
    candidates = [
        "C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _make_qr_image(data: str, box_size=8) -> Image.Image:
    qr = qrcode.QRCode(box_size=box_size, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")


def _wrap_text(draw, text, font, max_width):
    lines = []
    line = ""
    for ch in text:
        test = line + ch
        w = draw.textbbox((0, 0), test, font=font)[2]
        if w <= max_width:
            line = test
        else:
            if line:
                lines.append(line)
            line = ch
    if line:
        lines.append(line)
    return lines or [text]


def generate_print_label(material_id, info, out_file):
    img = Image.new("RGB", (LABEL_W, LABEL_H), "white")
    draw = ImageDraw.Draw(img)

    qr_img = _make_qr_image(material_id).resize((QR_SIZE, QR_SIZE), Image.Resampling.NEAREST)
    qx = (LABEL_W - QR_SIZE) // 2
    img.paste(qr_img, (qx, MARGIN))

    font_title = _get_font(22, bold=True)
    font_sub = _get_font(16)
    font_small = _get_font(14)

    y = MARGIN + QR_SIZE + 16
    max_w = LABEL_W - 2 * MARGIN

    for line in _wrap_text(draw, info["name"], font_title, max_w):
        bbox = draw.textbbox((0, 0), line, font=font_title)
        tw = bbox[2] - bbox[0]
        draw.text(((LABEL_W - tw) // 2, y), line, fill="black", font=font_title)
        y += 28

    y += 4
    sub_lines = [
        f"编码: {material_id}",
        f"货位: {info['zone']} {info['location']}",
    ]
    for line in sub_lines:
        bbox = draw.textbbox((0, 0), line, font=font_sub)
        tw = bbox[2] - bbox[0]
        draw.text(((LABEL_W - tw) // 2, y), line, fill="#333333", font=font_sub)
        y += 24

    draw.rectangle([4, 4, LABEL_W - 5, LABEL_H - 5], outline="#cccccc", width=2)
    draw.text((MARGIN, LABEL_H - 28), "慧储行者 · 扫码查货", fill="#888888", font=font_small)

    img.save(out_file, dpi=(300, 300))
    return img


def generate_all(out_dir=OUT_DIR):
    ensure_db()
    materials = load_materials()
    if not materials:
        print("数据库为空，请先运行: python init_db.py")
        return

    out_dir.mkdir(exist_ok=True)
    label_imgs = []

    for material_id, info in materials.items():
        qr_only = out_dir / f"{material_id}.png"
        _make_qr_image(material_id).save(qr_only)

        label_path = out_dir / f"{material_id}_label.png"
        label_img = generate_print_label(material_id, info, label_path)
        label_imgs.append(label_img)

        print(f"已生成: {qr_only.name}")
        print(f"       {label_path.name}  ({info['name']})")

    _save_a4_sheet(label_imgs, out_dir / "print_sheet_A4.png")
    print(f"\n共 {len(materials)} 个物料")
    print(f"打印推荐: {out_dir / 'print_sheet_A4.png'}  （A4 一页）")
    print(f"或单独打印: *_label.png")


def _save_a4_sheet(label_imgs, out_path):
    # A4 @ 150dpi 约 1240 × 1754
    sheet_w, sheet_h = 1240, 1754
    sheet = Image.new("RGB", (sheet_w, sheet_h), "white")

    cols, rows = 2, 3
    cell_w = sheet_w // cols
    cell_h = sheet_h // rows

    for i, label in enumerate(label_imgs):
        if i >= cols * rows:
            break
        r, c = divmod(i, cols)
        scale = min((cell_w - 40) / label.width, (cell_h - 40) / label.height)
        nw, nh = int(label.width * scale), int(label.height * scale)
        resized = label.resize((nw, nh), Image.Resampling.LANCZOS)
        x = c * cell_w + (cell_w - nw) // 2
        y = r * cell_h + (cell_h - nh) // 2
        sheet.paste(resized, (x, y))

    draw = ImageDraw.Draw(sheet)
    draw.text((40, sheet_h - 36), "慧储行者 QR 标签 · 剪下贴至对应物料", fill="#666666", font=_get_font(18))
    sheet.save(out_path, dpi=(150, 150))


if __name__ == "__main__":
    generate_all()
