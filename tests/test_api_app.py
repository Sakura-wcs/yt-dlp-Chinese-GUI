import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ytdlp_manager.api import create_app, parse_progress_from_logs, readable_error_logs, summarize_cookie_output
from ytdlp_manager.models import Channel


class ApiAppTests(unittest.TestCase):
    def test_status_returns_config_channels_and_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(create_app(Path(tmp)))

            response = client.get("/api/status")

            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["config"]["max_height"], 1080)
            self.assertEqual(data["config"]["audio_format"], "m4a")
            self.assertIn("single_video", data["source_types"])
            self.assertIn("audio", data["media_types"])
            self.assertEqual(len(data["channels"]), 0)

    def test_config_update_is_persisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(create_app(root))

            response = client.put("/api/config", json={"max_height": 1440, "audio_format": "mp3"})

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["max_height"], 1440)
            self.assertEqual(client.get("/api/status").json()["config"]["audio_format"], "mp3")

    def test_channels_can_be_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(create_app(Path(tmp)))
            payload = [
                {
                    "name": "测试频道",
                    "url": "https://www.youtube.com/@demo/videos",
                    "enabled": True,
                    "note": "api",
                }
            ]

            response = client.put("/api/channels", json=payload)

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()[0]["name"], "测试频道")
            self.assertEqual(client.get("/api/status").json()["channels"][0]["note"], "api")

    def test_start_download_returns_job_id_without_running_ytdlp_when_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(create_app(Path(tmp)))

            response = client.post(
                "/api/download",
                json={
                    "source_type": "single_video",
                    "media_type": "video",
                    "url": "https://youtu.be/demo",
                    "name": "预览任务",
                    "dry_run": True,
                },
            )

            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["status"], "queued")
            self.assertIn("job_id", data)
            self.assertEqual(client.get(f"/api/jobs/{data['job_id']}").json()["status"], "success")

    def test_batch_download_creates_one_job_per_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(create_app(Path(tmp)))

            response = client.post(
                "/api/download",
                json={
                    "source_type": "batch_urls",
                    "media_type": "video",
                    "url": "https://youtu.be/one\nhttps://youtu.be/two",
                    "name": "批量下载",
                    "dry_run": True,
                },
            )

            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(len(data["job_ids"]), 2)
            jobs = client.get("/api/jobs").json()
            self.assertEqual(len(jobs), 2)
            details = [client.get(f"/api/jobs/{job_id}").json() for job_id in data["job_ids"]]
            self.assertTrue(all("批量下载" in job["command"] for job in details))

    def test_logs_endpoint_hides_non_error_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(create_app(Path(tmp)))
            job = client.post(
                "/api/download",
                json={
                    "source_type": "single_video",
                    "media_type": "audio",
                    "url": "https://youtu.be/demo",
                    "name": "日志任务",
                    "dry_run": True,
                },
            ).json()

            response = client.get(f"/api/jobs/{job['job_id']}/logs")

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), [])

    def test_logs_endpoint_returns_only_human_readable_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(create_app(Path(tmp)))
            job = client.post(
                "/api/download",
                json={
                    "source_type": "single_video",
                    "media_type": "video",
                    "url": "https://youtu.be/demo",
                    "name": "错误日志任务",
                    "dry_run": True,
                },
            ).json()
            database = client.app.state.database_factory()
            database.append_log(job["job_id"], "[download]  42.5% of 20.00MiB")
            database.append_log(job["job_id"], "WARNING: [youtube] No supported JavaScript runtime could be found.")
            database.append_log(job["job_id"], "ERROR: [youtube] VIDEO_ID: Sign in to confirm you’re not a bot.")

            response = client.get(f"/api/jobs/{job['job_id']}/logs")

            self.assertEqual(response.status_code, 200)
            lines = [row["line"] for row in response.json()]
            self.assertEqual(len(lines), 2)
            self.assertTrue(any("缺少 JavaScript 运行时" in line for line in lines))
            self.assertTrue(any("YouTube 要求登录验证" in line for line in lines))
            self.assertFalse(any("[download]" in line for line in lines))

    def test_delete_finished_job_removes_history_and_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(create_app(Path(tmp)))
            job = client.post(
                "/api/download",
                json={
                    "source_type": "single_video",
                    "media_type": "audio",
                    "url": "https://youtu.be/demo",
                    "name": "可删除任务",
                    "dry_run": True,
                },
            ).json()

            response = client.delete(f"/api/jobs/{job['job_id']}")

            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["deleted"])
            self.assertEqual(client.get(f"/api/jobs/{job['job_id']}").status_code, 404)

    def test_running_job_without_active_thread_is_marked_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(create_app(root))
            database = client.app.state.database_factory()
            database.init()
            job_id = database.start_job(Channel("断开的任务", "https://youtu.be/demo", True, "single_video"), ["yt-dlp", "https://youtu.be/demo"])

            response = client.get(f"/api/jobs/{job_id}")

            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["status"], "failed")
            self.assertEqual(data["exit_code"], 124)
            logs = client.get(f"/api/jobs/{job_id}/logs").json()
            self.assertTrue(any("任务状态已恢复为失败" in row["line"] for row in logs))

    def test_readable_error_logs_translate_known_ytdlp_errors(self):
        rows = readable_error_logs(
            [
                "WARNING: [youtube] No supported JavaScript runtime could be found.",
                "ERROR: Could not copy Chrome cookie database.",
                "ERROR: Failed to decrypt with DPAPI.",
                "ERROR: [youtube] VIDEO_ID: Sign in to confirm you’re not a bot.",
                "[download] 100% of 1.00MiB",
            ]
        )

        self.assertEqual(len(rows), 4)
        self.assertIn("缺少 JavaScript 运行时", rows[0])
        self.assertIn("无法读取 Chrome Cookies", rows[1])
        self.assertIn("Chrome Cookies 解密失败", rows[2])
        self.assertIn("YouTube 要求登录验证", rows[3])

    def test_cookie_summary_explains_dpapi_decrypt_failure(self):
        summary = summarize_cookie_output(
            [
                "Extracting cookies from chrome",
                "ERROR: Failed to decrypt with DPAPI. See https://github.com/yt-dlp/yt-dlp/issues/10927 for more info",
            ],
            1,
        )

        self.assertIn("Chrome Cookies 解密失败", summary)
        self.assertIn("一键导出 Cookies", summary)

    def test_job_progress_parses_playlist_counts(self):
        progress = parse_progress_from_logs(
            [
                "[youtube:tab] Playlist test: Downloading 12 items",
                "[download] Downloading item 4 of 12",
                "[download]  25.0% of 10.00MiB at 1.00MiB/s ETA 00:07",
            ]
        )

        self.assertEqual(progress["mode"], "batch")
        self.assertEqual(progress["total"], 12)
        self.assertEqual(progress["completed"], 3)
        self.assertEqual(progress["remaining"], 9)
        self.assertAlmostEqual(progress["percent"], 27.1)

    def test_job_progress_parses_single_video_percent(self):
        progress = parse_progress_from_logs(["[download]  42.5% of 20.00MiB at 2.00MiB/s ETA 00:05"])

        self.assertEqual(progress["mode"], "single")
        self.assertEqual(progress["total"], 1)
        self.assertEqual(progress["completed"], 0)
        self.assertEqual(progress["percent"], 42.5)

    def test_cookie_test_requires_a_cookie_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(create_app(Path(tmp)))

            response = client.post("/api/cookies/test", json={})

            self.assertEqual(response.status_code, 400)

    @patch("ytdlp_manager.api.subprocess.run")
    def test_cookie_test_runs_ytdlp_without_downloading(self, run_mock):
        run_mock.return_value.returncode = 0
        run_mock.return_value.stdout = "Extracting cookies from chrome\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(create_app(root))
            client.put("/api/config", json={"cookies_from_browser": "chrome:Profile 1"})

            response = client.post("/api/cookies/test", json={"url": "https://www.youtube.com/@test/videos"})

            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertTrue(data["ok"])
            command = run_mock.call_args.args[0]
            self.assertIn("--cookies-from-browser", command)
            self.assertIn("chrome:Profile 1", command)
            self.assertIn("--simulate", command)
            self.assertIn("--skip-download", command)

    @patch("ytdlp_manager.api.subprocess.run")
    def test_cookie_export_saves_cookie_file_config_on_success(self, run_mock):
        run_mock.return_value.returncode = 0
        run_mock.return_value.stdout = "Extracting cookies from chrome\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = TestClient(create_app(root))
            client.put("/api/config", json={"cookies_from_browser": "chrome:Profile 1"})

            response = client.post(
                "/api/cookies/export",
                json={"output_path": "data\\youtube-cookies.txt", "url": "https://www.youtube.com/@test/videos"},
            )

            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertTrue(data["ok"])
            self.assertEqual(data["config"]["cookies_file"], "data\\youtube-cookies.txt")
            command = run_mock.call_args.args[0]
            self.assertIn("--cookies-from-browser", command)
            self.assertIn("--cookies", command)
            self.assertIn(str(root / "data" / "youtube-cookies.txt"), command)


if __name__ == "__main__":
    unittest.main()
