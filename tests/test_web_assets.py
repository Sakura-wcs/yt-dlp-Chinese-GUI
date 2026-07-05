import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "web" / "index.html"
APP_JS = ROOT / "web" / "assets" / "app.js"
STYLES = ROOT / "web" / "assets" / "styles.css"


class WebAssetsTests(unittest.TestCase):
    def test_visible_assets_no_longer_use_demo_wording(self):
        text = "\n".join(
            [
                INDEX.read_text(encoding="utf-8"),
                APP_JS.read_text(encoding="utf-8"),
                (ROOT / "README.md").read_text(encoding="utf-8"),
            ]
        )

        self.assertNotIn("Demo", text)
        self.assertNotIn("demo 版", text)
        self.assertNotIn("WebView2 Demo", text)

    def test_titlebar_drag_uses_bridge_only_from_drag_zone(self):
        html = INDEX.read_text(encoding="utf-8")
        js = APP_JS.read_text(encoding="utf-8")
        css = STYLES.read_text(encoding="utf-8")

        self.assertIn('class="window-drag-zone"', html)
        self.assertIn("start_drag", js)
        self.assertIn("drag_to", js)
        self.assertIn("end_drag", js)
        self.assertIn(".window-drag-zone", css)
        self.assertNotRegex(css, r"\.window-bar\s*\{[^}]*-webkit-app-region:\s*drag")

    def test_web_settings_include_tk_configuration_fields(self):
        html = INDEX.read_text(encoding="utf-8")
        js = APP_JS.read_text(encoding="utf-8")
        field_ids = [
            "playlistStart",
            "playlistEnd",
            "dateAfter",
            "maxDownloads",
            "ignoreErrors",
            "maxHeight",
            "mergeFormat",
            "embedThumbnail",
            "writeThumbnail",
            "embedMetadata",
            "writeSubs",
            "writeAutoSubs",
            "subLangs",
            "audioFormat",
            "ytdlpPath",
            "forceIpv4",
            "retries",
            "fragmentRetries",
            "concurrentFragments",
            "cookiesFromBrowser",
            "cookiesFile",
            "jsRuntimes",
            "cookieTestUrl",
            "cookieExportPath",
            "proxy",
            "rateLimit",
            "sleepRequests",
            "downloadDir",
            "archiveFile",
            "databaseDir",
            "extraArgs",
        ]

        for field_id in field_ids:
            self.assertIn(f'id="{field_id}"', html)
            self.assertIn(f'"{field_id}"', js)

    def test_cookie_tools_controls_are_present(self):
        html = INDEX.read_text(encoding="utf-8")
        js = APP_JS.read_text(encoding="utf-8")

        self.assertIn('id="testCookiesButton"', html)
        self.assertIn('id="exportCookiesButton"', html)
        self.assertIn('id="cookieToolResult"', html)
        self.assertIn("/api/cookies/test", js)
        self.assertIn("/api/cookies/export", js)

    def test_project_links_are_present(self):
        html = INDEX.read_text(encoding="utf-8")

        self.assertIn("https://github.com/yt-dlp/yt-dlp", html)
        self.assertIn("https://github.com/guokaigdg/animal-island-ui", html)

    def test_dashboard_progress_and_qq_copy_are_present(self):
        html = INDEX.read_text(encoding="utf-8")
        js = APP_JS.read_text(encoding="utf-8")
        css = STYLES.read_text(encoding="utf-8")

        self.assertIn('id="progressTitle"', html)
        self.assertIn('id="heroProgressBar"', html)
        self.assertIn('data-copy="921694953"', html)
        self.assertIn("/assets/ui/items/item-364.png", html)
        self.assertIn("renderDashboardProgress", js)
        self.assertIn("copyQqNumber", js)
        self.assertIn(".hero-progress-metrics", css)

    def test_dashboard_progress_does_not_reuse_finished_history(self):
        js = APP_JS.read_text(encoding="utf-8")

        self.assertIn("resetDashboardProgress", js)
        self.assertNotIn("activeJobs[0] || state.jobs[0]", js)

    def test_jobs_can_be_deleted_and_log_area_is_error_focused(self):
        html = INDEX.read_text(encoding="utf-8")
        js = APP_JS.read_text(encoding="utf-8")
        css = STYLES.read_text(encoding="utf-8")

        self.assertIn("错误日志", html)
        self.assertIn("deleteJob", js)
        self.assertIn('method: "DELETE"', js)
        self.assertIn("当前没有错误", js)
        self.assertIn("job-delete-button", js)
        self.assertIn(".error-log-box", css)

    def test_preview_ui_removed_and_batch_controls_present(self):
        html = INDEX.read_text(encoding="utf-8")
        js = APP_JS.read_text(encoding="utf-8")

        self.assertNotIn("命令预览", html)
        self.assertNotIn("previewCommand", js)
        self.assertIn('id="batchUrls"', html)
        self.assertIn('id="startBatchButton"', html)
        self.assertIn("batch_urls", js)

    def test_batch_download_is_top_level_and_third_party_copy_removed(self):
        html = INDEX.read_text(encoding="utf-8")
        js = APP_JS.read_text(encoding="utf-8")
        banned_terms = ["dou" + "yin", "抖" + "音"]

        self.assertIn('data-panel="batch"', html)
        self.assertIn('id="panel-batch"', html)
        self.assertIn('batch: "批量下载"', js)
        for term in banned_terms:
            self.assertNotIn(term, html.lower())
            self.assertNotIn(term, js.lower())

    def test_help_modal_notification_and_bottom_project_card_are_present(self):
        html = INDEX.read_text(encoding="utf-8")
        js = APP_JS.read_text(encoding="utf-8")
        css = STYLES.read_text(encoding="utf-8")

        self.assertIn("/assets/ui/items/item-474.png", html)
        self.assertIn('class="help-icon-button"', html)
        self.assertIn('id="helpModal"', html)
        self.assertIn("openHelpModal", js)
        self.assertIn("closeHelpModal", js)
        self.assertIn("const Notification", js)
        self.assertIn("Notification.success", js)
        self.assertIn("Notification.error", js)
        self.assertIn("duration: 3", js)
        self.assertIn("position: \"top\"", js)
        self.assertIn("margin-top: auto", css)
        self.assertIn(".animal-modal", css)
        self.assertIn(".animal-modal-shell", css)
        self.assertIn("border-radius: 24px", css)
        self.assertIn(".notification-root", css)

    def test_external_links_use_window_bridge(self):
        js = APP_JS.read_text(encoding="utf-8")

        self.assertIn("open_external_url", js)
        self.assertIn("event.preventDefault()", js)
        self.assertIn("openInternalLogin", js)
        self.assertIn("autoFixJsRuntime", js)

    def test_webview_wording_removed_and_brand_is_specific(self):
        html = INDEX.read_text(encoding="utf-8")

        self.assertIn("yt-dlp下载管理器", html)
        self.assertNotIn("<h1>下载管理器</h1>", html)
        self.assertNotIn("内置 WebView2 界面", html)
        self.assertNotIn("本地 WebView 界面", html)


if __name__ == "__main__":
    unittest.main()
