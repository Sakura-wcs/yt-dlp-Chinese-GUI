import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ytdlp_manager.models import AppConfig, Channel, DownloadRequest
from ytdlp_manager.ytdlp_command import build_ytdlp_command


class CommandTests(unittest.TestCase):
    def test_build_command_contains_incremental_archive_and_channel_url(self):
        root = Path("C:/demo")
        config = AppConfig(
            root_dir=root,
            ytdlp_path=root / "yt-dlp.exe",
            download_dir=root / "downloads",
            archive_file=root / "archive.txt",
            database_path=root / "manager.db",
            max_height=720,
            write_auto_subs=True,
            cookies_from_browser="chrome",
            proxy="socks5://127.0.0.1:1080",
            rate_limit="2M",
            sleep_requests=1,
        )
        channel = Channel("测试频道", "https://www.youtube.com/@test/videos")
        request = DownloadRequest(source_type="channel", media_type="video", url=channel.url, name=channel.name)

        cmd = build_ytdlp_command(config, request)

        self.assertIn("--download-archive", cmd)
        self.assertIn(str(root / "archive.txt"), cmd)
        self.assertIn("bv*[height<=720]+ba/b[height<=720]", cmd)
        self.assertIn("--write-auto-subs", cmd)
        self.assertIn("--cookies-from-browser", cmd)
        self.assertEqual(cmd[-1], channel.url)

    def test_audio_only_uses_extract_audio_and_default_m4a(self):
        root = Path("C:/demo")
        config = AppConfig(
            root_dir=root,
            ytdlp_path=root / "yt-dlp.exe",
            download_dir=root / "downloads",
            archive_file=root / "archive.txt",
            database_path=root / "manager.db",
        )
        request = DownloadRequest(source_type="single_video", media_type="audio", url="https://youtu.be/abc", name="单个视频")

        cmd = build_ytdlp_command(config, request)

        self.assertIn("--extract-audio", cmd)
        self.assertIn("--audio-format", cmd)
        self.assertIn("m4a", cmd)
        self.assertNotIn("--merge-output-format", cmd)

    def test_subtitles_only_skips_video_download(self):
        root = Path("C:/demo")
        config = AppConfig(
            root_dir=root,
            ytdlp_path=root / "yt-dlp.exe",
            download_dir=root / "downloads",
            archive_file=root / "archive.txt",
            database_path=root / "manager.db",
        )
        request = DownloadRequest(source_type="playlist", media_type="subtitles", url="https://youtube.com/playlist?list=x", name="字幕")

        cmd = build_ytdlp_command(config, request)

        self.assertIn("--skip-download", cmd)
        self.assertIn("--write-subs", cmd)
        self.assertIn("--write-auto-subs", cmd)

    def test_thumbnail_only_skips_video_download(self):
        root = Path("C:/demo")
        config = AppConfig(
            root_dir=root,
            ytdlp_path=root / "yt-dlp.exe",
            download_dir=root / "downloads",
            archive_file=root / "archive.txt",
            database_path=root / "manager.db",
        )
        request = DownloadRequest(source_type="single_video", media_type="thumbnail", url="https://youtu.be/abc", name="封面")

        cmd = build_ytdlp_command(config, request)

        self.assertIn("--skip-download", cmd)
        self.assertIn("--write-thumbnail", cmd)

    def test_youtube_auth_and_js_runtime_options_are_included_when_configured(self):
        root = Path("C:/demo")
        config = AppConfig(
            root_dir=root,
            ytdlp_path=root / "yt-dlp.exe",
            download_dir=root / "downloads",
            archive_file=root / "archive.txt",
            database_path=root / "manager.db",
            js_runtimes="deno:C:/tools/deno.exe",
            cookies_file=root / "cookies.txt",
        )
        request = DownloadRequest(source_type="single_video", media_type="video", url="https://youtu.be/abc", name="视频")

        cmd = build_ytdlp_command(config, request)

        self.assertIn("--js-runtimes", cmd)
        self.assertIn("deno:C:/tools/deno.exe", cmd)
        self.assertIn("--cookies", cmd)
        self.assertIn(str(root / "cookies.txt"), cmd)

    def test_batch_urls_use_fixed_batch_download_folder(self):
        root = Path("C:/demo")
        config = AppConfig(
            root_dir=root,
            ytdlp_path=root / "yt-dlp.exe",
            download_dir=root / "downloads",
            archive_file=root / "archive.txt",
            database_path=root / "manager.db",
        )
        request = DownloadRequest(
            source_type="single_video",
            media_type="video",
            url="https://youtu.be/abc",
            name="批量下载 1",
            output_folder="批量下载",
        )

        cmd = build_ytdlp_command(config, request)

        output_index = cmd.index("-o") + 1
        self.assertEqual(cmd[output_index], str(root / "downloads" / "批量下载" / "%(title)s.%(ext)s"))


if __name__ == "__main__":
    unittest.main()
