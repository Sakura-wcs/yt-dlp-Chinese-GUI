from __future__ import annotations

import socket
import sys
import threading
import time
from pathlib import Path

import uvicorn


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ytdlp_manager.api import create_app
from ytdlp_manager.window_bridge import AspectRatio, WindowBridge


def find_free_port(start: int = 17891) -> int:
    for port in range(start, start + 100):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError("没有找到可用端口")


def start_server(port: int) -> uvicorn.Server:
    config = uvicorn.Config(
        create_app(ROOT),
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="yt-dlp-webview-api", daemon=True)
    thread.start()
    wait_for_server(port)
    return server


def wait_for_server(port: int, timeout: float = 8.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.25)
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.05)
    raise RuntimeError("本地 Web 服务启动超时")


def main() -> None:
    initial_width = 1240
    initial_height = 820
    port = find_free_port()
    server = start_server(port)
    url = f"http://127.0.0.1:{port}"
    try:
        import webview
    except ImportError:
        print("WebView2 桌面壳需要安装 pywebview：")
        print("  python -m pip install pywebview")
        print(f"本地预览服务已启动：{url}")
        print("按 Ctrl+C 结束。")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            server.should_exit = True
        return

    bridge = WindowBridge(AspectRatio(initial_width, initial_height), ROOT)
    window = webview.create_window(
        "yt-dlp 中文下载管理器",
        url,
        js_api=bridge,
        width=initial_width,
        height=initial_height,
        min_size=(1040, 680),
        resizable=True,
        frameless=True,
        # Keep pywebview's global drag disabled. Dragging is handled only by
        # the custom 40px title bar through WindowBridge.start_drag/drag_to.
        easy_drag=False,
        shadow=True,
        text_select=True,
    )
    bridge.bind(window)
    bridge.start_aspect_ratio_guard()
    try:
        webview.start(gui="edgechromium", debug=False)
    except TypeError:
        webview.start(debug=False)
    finally:
        server.should_exit = True


if __name__ == "__main__":
    main()
