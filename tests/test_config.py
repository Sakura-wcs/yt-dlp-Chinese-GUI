import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ytdlp_manager.config import load_channels, load_config, save_channels, save_config
from ytdlp_manager.models import Channel


class ConfigTests(unittest.TestCase):
    def test_load_config_resolves_relative_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config.json").write_text(
                json.dumps(
                    {
                        "ytdlp_path": "tools\\yt-dlp.exe",
                        "download_dir": "media",
                        "archive_file": "archive.txt",
                        "database_dir": "db",
                    }
                ),
                encoding="utf-8",
            )
            config = load_config(root)

            self.assertEqual(config.download_dir, (root / "media").resolve())
            self.assertEqual(config.archive_file, (root / "archive.txt").resolve())
            self.assertEqual(config.database_path, (root / "data" / "manager.db").resolve())

    def test_load_channels_skips_empty_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "channels.json").write_text(
                json.dumps(
                    [
                        {"name": "A", "url": "https://example.com/a", "enabled": True},
                        {"name": "", "url": "https://example.com/skip"},
                    ]
                ),
                encoding="utf-8",
            )

            channels = load_channels(root)

            self.assertEqual(len(channels), 1)
            self.assertEqual(channels[0].name, "A")

    def test_save_config_is_loaded_without_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = load_config(root)
            config.max_height = 1440
            config.audio_format = "mp3"
            config.proxy = "socks5://127.0.0.1:1080"
            config.cookies_file = root / "cookies.txt"
            config.js_runtimes = "deno:C:/tools/deno.exe"

            save_config(config)
            reloaded = load_config(root)

            self.assertEqual(reloaded.max_height, 1440)
            self.assertEqual(reloaded.audio_format, "mp3")
            self.assertEqual(reloaded.proxy, "socks5://127.0.0.1:1080")
            self.assertEqual(reloaded.cookies_file, (root / "cookies.txt").resolve())
            self.assertEqual(reloaded.js_runtimes, "deno:C:/tools/deno.exe")

    def test_default_database_dir_uses_project_data_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = load_config(Path(tmp))

            self.assertEqual(config.database_dir, (Path(tmp) / "data").resolve())
            self.assertEqual(config.database_path, (Path(tmp) / "data" / "manager.db").resolve())
            self.assertEqual(config.database_path.name, "manager.db")

    def test_save_channels_preserves_order_and_enabled_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            channels = [
                Channel("B", "https://example.com/b", False, "second"),
                Channel("A", "https://example.com/a", True, "first"),
            ]

            save_channels(root, channels)
            reloaded = load_channels(root)

            self.assertEqual([channel.name for channel in reloaded], ["B", "A"])
            self.assertFalse(reloaded[0].enabled)
            self.assertEqual(reloaded[1].note, "first")


if __name__ == "__main__":
    unittest.main()
