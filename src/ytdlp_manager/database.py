from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from .models import Channel


class DownloadDatabase:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def init(self) -> None:
        conn = self.connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS channels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    url TEXT NOT NULL UNIQUE,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS download_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel_url TEXT NOT NULL,
                    channel_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    command TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    exit_code INTEGER
                );

                CREATE TABLE IF NOT EXISTS download_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id INTEGER NOT NULL,
                    line TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(job_id) REFERENCES download_jobs(id)
                );

                CREATE TABLE IF NOT EXISTS works (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id INTEGER,
                    author TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL DEFAULT '',
                    media_type TEXT NOT NULL DEFAULT '',
                    source_url TEXT NOT NULL DEFAULT '',
                    file_path TEXT NOT NULL DEFAULT '',
                    published_at TEXT NOT NULL DEFAULT '',
                    downloaded_at TEXT NOT NULL,
                    FOREIGN KEY(job_id) REFERENCES download_jobs(id)
                );
                """
            )
            conn.commit()
        finally:
            conn.close()

    def upsert_channel(self, channel: Channel) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        conn = self.connect()
        try:
            conn.execute(
                """
                INSERT INTO channels (name, url, enabled, note, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(url) DO UPDATE SET
                    name = excluded.name,
                    enabled = excluded.enabled,
                    note = excluded.note,
                    updated_at = excluded.updated_at
                """,
                (channel.name, channel.url, int(channel.enabled), channel.note, now, now),
            )
            conn.commit()
        finally:
            conn.close()

    def sync_channels(self, channels: list[Channel]) -> None:
        for channel in channels:
            self.upsert_channel(channel)

    def start_job(self, channel: Channel, command: list[str]) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        conn = self.connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO download_jobs
                    (channel_url, channel_name, status, command, started_at)
                VALUES (?, ?, 'running', ?, ?)
                """,
                (channel.url, channel.name, " ".join(command), now),
            )
            job_id = int(cur.lastrowid)
            conn.commit()
            return job_id
        finally:
            conn.close()

    def append_log(self, job_id: int, line: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        conn = self.connect()
        try:
            conn.execute(
                "INSERT INTO download_logs (job_id, line, created_at) VALUES (?, ?, ?)",
                (job_id, line.rstrip(), now),
            )
            conn.commit()
        finally:
            conn.close()

    def finish_job(self, job_id: int, exit_code: int) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        status = "success" if exit_code == 0 else "failed"
        conn = self.connect()
        try:
            conn.execute(
                """
                UPDATE download_jobs
                SET status = ?, finished_at = ?, exit_code = ?
                WHERE id = ?
                """,
                (status, now, exit_code, job_id),
            )
            conn.commit()
        finally:
            conn.close()

    def fail_running_job(self, job_id: int, exit_code: int = 124, reason: str = "任务状态已恢复为失败：后台下载进程已结束或失去连接。") -> bool:
        now = datetime.now().isoformat(timespec="seconds")
        conn = self.connect()
        try:
            row = conn.execute("SELECT status FROM download_jobs WHERE id = ?", (job_id,)).fetchone()
            if row is None or row["status"] != "running":
                return False
            conn.execute(
                """
                UPDATE download_jobs
                SET status = 'failed', finished_at = ?, exit_code = ?
                WHERE id = ? AND status = 'running'
                """,
                (now, exit_code, job_id),
            )
            conn.execute(
                "INSERT INTO download_logs (job_id, line, created_at) VALUES (?, ?, ?)",
                (job_id, reason, now),
            )
            conn.commit()
            return True
        finally:
            conn.close()

    def delete_job(self, job_id: int) -> bool:
        conn = self.connect()
        try:
            row = conn.execute("SELECT id FROM download_jobs WHERE id = ?", (job_id,)).fetchone()
            if row is None:
                return False
            conn.execute("DELETE FROM download_logs WHERE job_id = ?", (job_id,))
            conn.execute("DELETE FROM download_jobs WHERE id = ?", (job_id,))
            conn.commit()
            return True
        finally:
            conn.close()

    def recent_jobs(self, limit: int = 20) -> list[sqlite3.Row]:
        conn = self.connect()
        try:
            return list(
                conn.execute(
                    """
                    SELECT id, channel_name, status, started_at, finished_at, exit_code
                    FROM download_jobs
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                )
            )
        finally:
            conn.close()

    def get_job(self, job_id: int) -> sqlite3.Row | None:
        conn = self.connect()
        try:
            return conn.execute(
                """
                SELECT id, channel_url, channel_name, status, command,
                       started_at, finished_at, exit_code
                FROM download_jobs
                WHERE id = ?
                """,
                (job_id,),
            ).fetchone()
        finally:
            conn.close()

    def job_logs(self, job_id: int, after_id: int = 0, limit: int = 300) -> list[sqlite3.Row]:
        conn = self.connect()
        try:
            return list(
                conn.execute(
                    """
                    SELECT id, line, created_at
                    FROM download_logs
                    WHERE job_id = ? AND id > ?
                    ORDER BY id ASC
                    LIMIT ?
                    """,
                    (job_id, after_id, limit),
                )
            )
        finally:
            conn.close()
