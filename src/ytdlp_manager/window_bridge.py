from __future__ import annotations

import threading
import time
import webbrowser
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import timezone
from email.utils import parsedate_to_datetime
from http.cookies import Morsel, SimpleCookie
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AspectRatio:
    width: int
    height: int

    @property
    def value(self) -> float:
        return self.width / self.height


class WindowBridge:
    def __init__(self, ratio: AspectRatio = AspectRatio(1240, 820), root_dir: Path | None = None):
        self._window: Any | None = None
        self._root_dir = root_dir or Path.cwd()
        self._login_window: Any | None = None
        self._login_platform = "youtube"
        self._maximized = False
        self._ratio = ratio
        self._ratio_guard_running = False
        self._drag_origin: tuple[int, int, int, int] | None = None

    def bind(self, window: Any) -> None:
        self._window = window

    def minimize(self) -> dict[str, str]:
        if self._window is not None:
            self._window.minimize()
        return {"status": "ok"}

    def toggle_maximize(self) -> dict[str, str | bool]:
        if self._window is None:
            return {"status": "missing-window", "maximized": False}
        if self._maximized:
            self._window.restore()
            self._maximized = False
        else:
            self._window.maximize()
            self._maximized = True
        return {"status": "ok", "maximized": self._maximized}

    def close(self) -> dict[str, str]:
        if self._window is not None:
            self._window.destroy()
        return {"status": "ok"}

    def open_external_url(self, url: str) -> dict[str, str]:
        if not url.startswith(("https://", "http://")):
            return {"status": "rejected", "message": "只允许打开 http/https 链接"}
        webbrowser.open(url)
        return {"status": "ok"}

    def open_login_window(self, platform: str = "youtube") -> dict[str, str]:
        urls = {
            "youtube": "https://www.youtube.com/",
        }
        target = urls.get(platform, urls["youtube"])
        try:
            import webview

            self._login_platform = platform if platform in urls else "youtube"
            self._login_window = webview.create_window(
                f"{self._login_platform} 登录",
                target,
                width=980,
                height=720,
                resizable=True,
                text_select=True,
            )
            return {"status": "ok", "message": "请在弹出的窗口完成登录，然后点击保存登录 Cookies"}
        except Exception as exc:
            return {"status": "failed", "message": f"无法打开登录窗口：{exc}"}

    def save_login_cookies(self, platform: str = "youtube") -> dict[str, str]:
        if self._login_window is None:
            return {"status": "failed", "message": "请先打开内部登录窗口并完成登录"}
        try:
            cookies = self._login_window.get_cookies()
        except Exception as exc:
            return {"status": "failed", "message": f"无法读取 WebView Cookies：{exc}"}
        cookie_file = self._root_dir / "data" / "cookies" / f"{platform or self._login_platform}.txt"
        cookie_file.parent.mkdir(parents=True, exist_ok=True)
        lines = cookies_to_netscape(cookies)
        if not lines:
            return {
                "status": "failed",
                "message": f"没有导出到可用 Cookies。WebView 返回：{describe_cookie_payload(cookies)}。请确认登录后页面已回到目标网站。",
            }
        cookie_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return {"status": "ok", "cookies_file": str(cookie_file.relative_to(self._root_dir))}

    def state(self) -> dict[str, bool]:
        return {"maximized": self._maximized}

    def start_drag(self, screen_x: int, screen_y: int) -> dict[str, str]:
        if self._window is not None:
            self._drag_origin = (int(screen_x), int(screen_y), int(self._window.x), int(self._window.y))
        return {"status": "ok"}

    def drag_to(self, screen_x: int, screen_y: int) -> dict[str, str]:
        if self._window is not None and self._drag_origin is not None and not self._maximized:
            origin_x, origin_y, window_x, window_y = self._drag_origin
            self._window.move(window_x + int(screen_x) - origin_x, window_y + int(screen_y) - origin_y)
        return {"status": "ok"}

    def end_drag(self) -> dict[str, str]:
        self._drag_origin = None
        return {"status": "ok"}

    def start_aspect_ratio_guard(self, interval: float = 0.18) -> None:
        if self._ratio_guard_running:
            return
        self._ratio_guard_running = True
        thread = threading.Thread(
            target=self._aspect_ratio_loop,
            args=(interval,),
            name="webview-aspect-ratio-guard",
            daemon=True,
        )
        thread.start()

    def _aspect_ratio_loop(self, interval: float) -> None:
        last_size: tuple[int, int] | None = None
        while self._ratio_guard_running:
            time.sleep(interval)
            if self._window is None or self._maximized:
                continue
            try:
                width = int(self._window.width)
                height = int(self._window.height)
            except Exception:
                continue
            if width <= 0 or height <= 0:
                continue
            current_size = (width, height)
            if current_size == last_size:
                continue
            target_width, target_height = self._fit_size(width, height, last_size)
            if abs(target_width - width) > 2 or abs(target_height - height) > 2:
                try:
                    self._window.resize(target_width, target_height)
                    current_size = (target_width, target_height)
                except Exception:
                    pass
            last_size = current_size

    def _fit_size(self, width: int, height: int, last_size: tuple[int, int] | None) -> tuple[int, int]:
        if last_size is None:
            return width, round(width / self._ratio.value)
        last_width, last_height = last_size
        width_delta = abs(width - last_width)
        height_delta = abs(height - last_height)
        if width_delta >= height_delta:
            return width, round(width / self._ratio.value)
        return round(height * self._ratio.value), height


def cookies_to_netscape(cookies: Any) -> list[str]:
    rows = ["# Netscape HTTP Cookie File", "# Generated by yt-dlp 中文下载管理器"]
    for item in _iter_cookie_items(cookies):
        cookie = _normalize_cookie(item)
        domain = str(cookie.get("domain") or cookie.get("host") or "")
        name = str(cookie.get("name") or "")
        value = str(cookie.get("value") or "")
        if not domain or not name:
            continue
        include_subdomains = "TRUE" if domain.startswith(".") else "FALSE"
        path = str(cookie.get("path") or "/")
        secure = "TRUE" if cookie.get("secure") else "FALSE"
        expires = str(_cookie_expiry(cookie.get("expires") or cookie.get("expiry") or cookie.get("expirationDate") or 0))
        rows.append("\t".join([domain, include_subdomains, path, secure, expires, name, value]))
    return rows if len(rows) > 2 else []


def _iter_cookie_items(cookies: Any) -> Iterable[Any]:
    if isinstance(cookies, SimpleCookie):
        yield from cookies.values()
        return
    if isinstance(cookies, dict):
        for domain, values in cookies.items():
            if isinstance(values, dict):
                for name, value in values.items():
                    if isinstance(value, (dict, object)) and not isinstance(value, (str, bytes, int, float, bool)):
                        cookie = _normalize_cookie(value)
                        cookie.setdefault("domain", domain)
                        cookie.setdefault("name", name)
                        yield cookie
                    else:
                        yield {"domain": domain, "name": name, "value": value}
            elif _is_non_string_iterable(values):
                for value in values:
                    cookie = _normalize_cookie(value)
                    cookie.setdefault("domain", domain)
                    yield cookie
            else:
                yield {"domain": domain, "name": str(domain), "value": values}
    elif _is_non_string_iterable(cookies):
        yield from cookies


def _normalize_cookie(cookie: Any) -> dict[str, Any]:
    if isinstance(cookie, Morsel):
        return {
            "domain": cookie["domain"],
            "name": cookie.key,
            "value": cookie.value,
            "path": cookie["path"],
            "secure": bool(cookie["secure"]),
            "httponly": bool(cookie["httponly"]),
            "expires": cookie["expires"],
        }
    if isinstance(cookie, SimpleCookie):
        values = list(cookie.values())
        return _normalize_cookie(values[0]) if values else {}
    if isinstance(cookie, dict):
        return dict(cookie)
    return {
        key: getattr(cookie, key)
        for key in ("domain", "host", "name", "value", "path", "secure", "expires", "expiry", "expirationDate")
        if hasattr(cookie, key)
    }


def _is_non_string_iterable(value: Any) -> bool:
    return isinstance(value, Iterable) and not isinstance(value, (str, bytes, bytearray))


def _cookie_expiry(value: Any) -> int:
    if not value:
        return 0
    try:
        return int(float(value))
    except (TypeError, ValueError):
        pass
    try:
        parsed = parsedate_to_datetime(str(value))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return int(parsed.timestamp())
    except (TypeError, ValueError, OverflowError):
        return 0


def describe_cookie_payload(cookies: Any) -> str:
    if isinstance(cookies, SimpleCookie):
        return f"SimpleCookie({len(cookies)} 个)"
    if isinstance(cookies, dict):
        return f"dict({len(cookies)} 项)"
    if _is_non_string_iterable(cookies):
        items = list(cookies)
        names = ", ".join(type(item).__name__ for item in items[:3]) or "空"
        return f"{type(cookies).__name__}({len(items)} 项：{names})"
    return type(cookies).__name__
