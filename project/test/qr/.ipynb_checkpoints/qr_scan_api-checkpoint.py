# -*- coding: utf-8 -*-
"""
QR 扫描 API（供主程序 / Notebook 合并调用）

示例:
    from qr_scan_api import QrScanner

    def on_scan(material_id, info):
        print_scan_result(material_id, info)
        if info:
            ...  # 引路、语音等

    scanner = QrScanner()
    scanner.run(on_scan=on_scan)          # 阻塞循环，Jupyter 内可跑
    # 或
    material_id, info = scanner.scan_once()  # 扫一次
"""

import time

import cv2
from pyzbar import pyzbar

from camera_display import DISPLAY_INLINE, destroy_display, open_camera, reset_inline_display, show_frame
from material_db import ensure_db, get_material_info, print_scan_result


class QrScanner:
    def __init__(
        self,
        camera_index=0,
        scan_cooldown=2.0,
        display_mode=DISPLAY_INLINE,
        show_window=True,
    ):
        self.camera_index = camera_index
        self.scan_cooldown = scan_cooldown
        self.display_mode = display_mode if show_window else None
        self._cap = None
        self._last_id = ""
        self._last_time = 0.0
        ensure_db()

    def _open(self):
        if self._cap is None:
            self._cap = open_camera(self.camera_index)
            if not self._cap.isOpened():
                raise RuntimeError(f"无法打开摄像头 {self.camera_index}")

    def stop(self):
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        if self.display_mode:
            destroy_display(self.display_mode)

    def _decode_frame(self, frame):
        results = []
        for obj in pyzbar.decode(frame):
            material_id = obj.data.decode("utf-8").strip()
            x, y, w, h = obj.rect
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(
                frame,
                material_id,
                (x, max(y - 8, 0)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (0, 255, 0),
                1,
            )
            results.append(material_id)
        return results

    def _should_fire(self, material_id):
        now = time.time()
        if material_id != self._last_id or (now - self._last_time) > self.scan_cooldown:
            self._last_id = material_id
            self._last_time = now
            return True
        return False

    def scan_once(self, timeout_sec=10):
        """在 timeout 内尝试识别一次 QR，返回 (material_id, info) 或 (None, None)。"""
        self._open()
        deadline = time.time() + timeout_sec
        while time.time() < deadline:
            ret, frame = self._cap.read()
            if not ret:
                continue
            for material_id in self._decode_frame(frame):
                return material_id, get_material_info(material_id)
            if self.display_mode:
                show_frame(frame, mode=self.display_mode, title="QR Scan")
            time.sleep(0.05)
        return None, None

    def run(
        self,
        on_scan=None,
        auto_print=True,
        max_scans=0,
    ):
        """
        持续扫描。on_scan(material_id, info) 为自定义回调。
        max_scans=0 表示不限次数；Jupyter 中用 Kernel → Interrupt 停止。
        """
        reset_inline_display()
        self._open()
        scan_count = 0
        try:
            while True:
                ret, frame = self._cap.read()
                if not ret:
                    continue

                for material_id in self._decode_frame(frame):
                    if not self._should_fire(material_id):
                        continue
                    scan_count += 1
                    info = get_material_info(material_id)
                    if auto_print:
                        print_scan_result(material_id, info, scan_index=scan_count)
                    if on_scan:
                        on_scan(material_id, info, scan_count)

                    if max_scans > 0 and scan_count >= max_scans:
                        return scan_count

                if self.display_mode:
                    show_frame(frame, mode=self.display_mode, title="QR Scan")
                time.sleep(0.05)
        finally:
            self.stop()
        return scan_count
