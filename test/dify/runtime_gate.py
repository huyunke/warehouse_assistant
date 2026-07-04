# -*- coding: utf-8 -*-
"""
Dify RAG 运行时门控：仅在「非 QR 扫描、非 QR 扫描模式、非出入库、非巡检」时允许调用 Dify。

主 Notebook 在 QR 扫描窗口前后调用 set_qr_scanning()；
说「开始扫描」进入 QR 模式时调用 set_qr_mode_active()；
出入库模式变化时调用 sync_stock_session() 或 set_stock_mode()；
巡检模式变化时调用 set_patrol_active()。
"""

import threading

MODE_IDLE = "idle"
MODE_OUTBOUND = "outbound"
MODE_INBOUND = "inbound"


class DifyRuntimeGate:
    """线程安全的 Dify 可用性开关。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._qr_scanning = False
        self._qr_mode_active = False
        self._stock_mode = MODE_IDLE
        self._patrol_active = False
        self._crawling = False

    def set_qr_scanning(self, active):
        with self._lock:
            self._qr_scanning = bool(active)

    def is_qr_scanning(self):
        with self._lock:
            return self._qr_scanning

    def set_qr_mode_active(self, active):
        with self._lock:
            self._qr_mode_active = bool(active)

    def is_qr_mode_active(self):
        with self._lock:
            return self._qr_mode_active

    def set_stock_mode(self, mode):
        with self._lock:
            if mode in (MODE_IDLE, MODE_OUTBOUND, MODE_INBOUND):
                self._stock_mode = mode
            else:
                self._stock_mode = MODE_IDLE

    def stock_mode(self):
        with self._lock:
            return self._stock_mode

    def is_stock_active(self):
        with self._lock:
            return self._stock_mode != MODE_IDLE

    def set_patrol_active(self, active):
        with self._lock:
            self._patrol_active = bool(active)

    def is_patrol_active(self):
        with self._lock:
            return self._patrol_active

    def set_crawling(self, active):
        with self._lock:
            self._crawling = bool(active)

    def is_crawling(self):
        with self._lock:
            return self._crawling

    def allow_dify(self):
        with self._lock:
            return (
                (not self._qr_scanning)
                and (not self._qr_mode_active)
                and (self._stock_mode == MODE_IDLE)
                and (not self._patrol_active)
                and (not self._crawling)
            )

    def block_reason(self):
        with self._lock:
            if self._qr_scanning:
                return "qr_scanning"
            if self._qr_mode_active:
                return "qr_mode"
            if self._crawling:
                return "crawling"
            if self._patrol_active:
                return "patrol"
            if self._stock_mode == MODE_OUTBOUND:
                return "outbound"
            if self._stock_mode == MODE_INBOUND:
                return "inbound"
            return ""

    def sync_stock_session(self, stock_session):
        """从 StockSession 同步出入库模式。"""
        if stock_session is None:
            self.set_stock_mode(MODE_IDLE)
            return
        mode = getattr(stock_session, "mode", MODE_IDLE)
        mapping = {
            "idle": MODE_IDLE,
            "outbound": MODE_OUTBOUND,
            "inbound": MODE_INBOUND,
            "正常": MODE_IDLE,
            "出库中": MODE_OUTBOUND,
            "入库中": MODE_INBOUND,
        }
        self.set_stock_mode(mapping.get(mode, mode if mode in (MODE_IDLE, MODE_OUTBOUND, MODE_INBOUND) else MODE_IDLE))


gate = DifyRuntimeGate()


def set_qr_scanning(active):
    gate.set_qr_scanning(active)


def set_qr_mode_active(active):
    gate.set_qr_mode_active(active)


def is_qr_mode_active():
    return gate.is_qr_mode_active()


def sync_stock_session(stock_session):
    gate.sync_stock_session(stock_session)


def allow_dify():
    return gate.allow_dify()


def set_patrol_active(active):
    gate.set_patrol_active(active)


def is_patrol_active():
    return gate.is_patrol_active()


def set_crawling(active):
    gate.set_crawling(active)


def is_crawling():
    return gate.is_crawling()
