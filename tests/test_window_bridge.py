import sys
import unittest
from http.cookies import SimpleCookie
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ytdlp_manager.window_bridge import AspectRatio, WindowBridge, cookies_to_netscape


class FakeWindow:
    def __init__(self):
        self.calls = []
        self.width = 1240
        self.height = 820
        self.x = 100
        self.y = 80

    def minimize(self):
        self.calls.append("minimize")

    def maximize(self):
        self.calls.append("maximize")

    def restore(self):
        self.calls.append("restore")

    def destroy(self):
        self.calls.append("destroy")

    def resize(self, width, height):
        self.calls.append(("resize", width, height))
        self.width = width
        self.height = height

    def move(self, x, y):
        self.calls.append(("move", x, y))
        self.x = x
        self.y = y


class CookieObject:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


class WindowBridgeTests(unittest.TestCase):
    def test_window_controls_call_underlying_window(self):
        window = FakeWindow()
        bridge = WindowBridge()
        bridge.bind(window)

        bridge.minimize()
        first = bridge.toggle_maximize()
        second = bridge.toggle_maximize()
        bridge.close()

        self.assertEqual(window.calls, ["minimize", "maximize", "restore", "destroy"])
        self.assertTrue(first["maximized"])
        self.assertFalse(second["maximized"])

    def test_fit_size_keeps_configured_aspect_ratio(self):
        bridge = WindowBridge(AspectRatio(16, 9))

        self.assertEqual(bridge._fit_size(1600, 900, (1200, 675)), (1600, 900))
        self.assertEqual(bridge._fit_size(1200, 800, (1200, 675)), (1422, 800))

    def test_drag_moves_window_from_titlebar_coordinates(self):
        window = FakeWindow()
        bridge = WindowBridge()
        bridge.bind(window)

        bridge.start_drag(300, 200)
        bridge.drag_to(360, 245)
        bridge.end_drag()

        self.assertIn(("move", 160, 125), window.calls)

    def test_cookie_export_accepts_webview_cookie_objects(self):
        rows = cookies_to_netscape(
            [
                CookieObject(
                    domain=".youtube.com",
                    name="LOGIN_INFO",
                    value="token",
                    path="/",
                    secure=True,
                    expires=1893456000,
                )
            ]
        )

        self.assertIn(".youtube.com\tTRUE\t/\tTRUE\t1893456000\tLOGIN_INFO\ttoken", rows)

    def test_cookie_export_accepts_domain_grouped_cookie_objects(self):
        rows = cookies_to_netscape(
            {
                ".youtube.com": [
                    CookieObject(name="SID", value="abc", path="/", secure=True, expirationDate=1893456000)
                ]
            }
        )

        self.assertIn(".youtube.com\tTRUE\t/\tTRUE\t1893456000\tSID\tabc", rows)

    def test_cookie_export_accepts_pywebview_simple_cookie_output(self):
        cookie = SimpleCookie()
        cookie["LOGIN_INFO"] = "token"
        cookie["LOGIN_INFO"]["domain"] = ".youtube.com"
        cookie["LOGIN_INFO"]["path"] = "/"
        cookie["LOGIN_INFO"]["expires"] = "Tue, 01 Jan 2030 00:00:00 GMT"
        cookie["LOGIN_INFO"]["secure"] = True
        cookie["LOGIN_INFO"]["httponly"] = True

        rows = cookies_to_netscape([cookie])

        self.assertIn(".youtube.com\tTRUE\t/\tTRUE\t1893456000\tLOGIN_INFO\ttoken", rows)


if __name__ == "__main__":
    unittest.main()
