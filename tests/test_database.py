import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ytdlp_manager.database import DownloadDatabase
from ytdlp_manager.models import Channel


class DatabaseTests(unittest.TestCase):
    def test_database_records_job_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = DownloadDatabase(Path(tmp) / "manager.db")
            db.init()
            channel = Channel("频道", "https://example.com/videos")
            db.sync_channels([channel])

            job_id = db.start_job(channel, ["yt-dlp", channel.url])
            db.append_log(job_id, "hello")
            db.finish_job(job_id, 0)

            jobs = db.recent_jobs()
            self.assertEqual(len(jobs), 1)
            self.assertEqual(jobs[0]["status"], "success")
            self.assertEqual(jobs[0]["exit_code"], 0)

    def test_database_initializes_works_archive_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = DownloadDatabase(Path(tmp) / "manager.db")
            db.init()
            conn = db.connect()
            try:
                row = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'works'"
                ).fetchone()
            finally:
                conn.close()

            self.assertIsNotNone(row)


if __name__ == "__main__":
    unittest.main()
