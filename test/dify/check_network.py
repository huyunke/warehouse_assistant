#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dify 网络连通性诊断（在小车上运行）。

用法:
    python dify/check_network.py
"""

import socket
import subprocess
import sys
from urllib.parse import urlparse

from load_project import setup_dify_paths

setup_dify_paths()

from dify_config import DIFY_API_KEY, DIFY_BASE_URL, REQUEST_TIMEOUT


def _run(cmd):
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        out = (result.stdout or "") + (result.stderr or "")
        return result.returncode, out.strip()
    except Exception as exc:
        return -1, str(exc)


def _local_ips():
    ips = []
    code, out = _run(["hostname", "-I"])
    if code == 0 and out:
        ips.extend(out.split())
    return ips or ["（未知）"]


def _tcp_check(host, port, timeout=3):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, "端口可连通"
    except socket.timeout:
        return False, "连接超时（可能被防火墙拦截或 IP 不对）"
    except ConnectionRefusedError:
        return False, "连接被拒绝（该 IP 可达，但 Dify 未在该端口监听）"
    except OSError as exc:
        return False, f"无法到达 {host}:{port}（{exc}）"


def _api_url():
    base = DIFY_BASE_URL.rstrip("/")
    if base.endswith("/v1"):
        return f"{base}/chat-messages"
    return f"{base}/v1/chat-messages"


def diagnose():
    parsed = urlparse(DIFY_BASE_URL)
    host = parsed.hostname or ""
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    api_url = _api_url()

    print("=" * 56)
    print("Dify 网络诊断")
    print("=" * 56)
    print(f"配置地址     : {DIFY_BASE_URL}")
    print(f"解析目标     : {host}:{port}")
    print(f"API 端点     : {api_url}")
    print(f"API Key      : {'已配置' if DIFY_API_KEY else '未配置'}")
    print(f"小车本机 IP  : {', '.join(_local_ips())}")
    print("-" * 56)

    if not host:
        print("❌ DIFY_BASE_URL 格式错误，需形如 http://192.168.1.100")
        return False

    ok, msg = _tcp_check(host, port)
    print(f"TCP 探测     : {'✅' if ok else '❌'} {msg}")

    if host in ("127.0.0.1", "localhost"):
        print("\n⚠️  当前填的是 localhost。")
        print("   若 Dify 跑在 PC 上，必须改成 PC 的局域网 IP。")
        print("   若 Dify 跑在小车上（bringup_dify.sh），localhost 才正确。")

    if host.startswith("192.168.43."):
        print("\n⚠️  192.168.43.x 常见于手机热点。")
        print("   PC 开热点后 IP 可能变化，请在 PC 上重新查 IP 并更新 dify_config.py。")

    print("-" * 56)
    try:
        import requests

        resp = requests.post(
            api_url,
            headers={
                "Authorization": f"Bearer {DIFY_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "inputs": {},
                "query": "ping",
                "response_mode": "blocking",
                "user": "network-check",
            },
            timeout=min(REQUEST_TIMEOUT, 15),
        )
        if resp.status_code == 200:
            print("HTTP API 测试 : ✅ 成功，Dify 可正常调用")
            return True
        print(f"HTTP API 测试 : ⚠️  网络已通，但 API 返回 {resp.status_code}")
        print(f"              {resp.text[:300]}")
        if resp.status_code == 401:
            print("              → 检查 DIFY_API_KEY 是否正确")
        return False
    except requests.exceptions.ConnectionError:
        print("HTTP API 测试 : ❌ 无法建立 HTTP 连接")
    except requests.exceptions.Timeout:
        print("HTTP API 测试 : ❌ HTTP 请求超时")
    except ImportError:
        print("HTTP API 测试 : 跳过（未安装 requests）")
        return ok
    except Exception as exc:
        print(f"HTTP API 测试 : ❌ {exc}")

    print("\n排查建议（按顺序）：")
    print("  1. PC 浏览器打开 http://localhost ，确认 Dify 正在运行")
    print("  2. PC 上查当前 IP（Windows: ipconfig，Mac: ifconfig）")
    print("  3. 更新 dify/dify_config.py 里的 DIFY_BASE_URL")
    print("  4. 小车与 PC 连同一 WiFi/热点")
    print("  5. PC 防火墙放行 80 端口（Docker 默认）")
    print("  6. 或在 PC 测试: curl http://小车IP  确认双向同网段")
    print("  7. 若仍不行，在小车执行 sh ~/bringup_dify.sh，地址改 http://127.0.0.1")
    print("=" * 56)
    return False


def main():
    ok = diagnose()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
