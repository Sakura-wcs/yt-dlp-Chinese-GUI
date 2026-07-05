from __future__ import annotations

import subprocess
from collections.abc import Callable, Iterable

from .database import DownloadDatabase
from .models import AppConfig, Channel, DownloadRequest
from .ytdlp_command import build_ytdlp_command


LogCallback = Callable[[str], None]


class Downloader:
    def __init__(self, config: AppConfig, database: DownloadDatabase):
        self.config = config
        self.database = database

    def refresh_config(self, config: AppConfig) -> None:
        self.config = config

    def download_channel(self, channel: Channel, media_type: str = "video", on_log: LogCallback | None = None) -> int:
        request = DownloadRequest(source_type="channel", media_type=media_type, url=channel.url, name=channel.name)
        return self.download_request(request, on_log)

    def download_request(self, request: DownloadRequest, on_log: LogCallback | None = None) -> int:
        self.config.download_dir.mkdir(parents=True, exist_ok=True)
        self.config.archive_file.parent.mkdir(parents=True, exist_ok=True)
        self.config.archive_file.touch(exist_ok=True)

        channel = Channel(request.name or request.url, request.url, True, request.source_type)
        command = build_ytdlp_command(self.config, request)
        job_id = self.database.start_job(channel, command)
        self._log(job_id, f"开始下载：{channel.name}", on_log)
        self._log(job_id, "命令：" + " ".join(command), on_log)

        process = subprocess.Popen(
            command,
            cwd=self.config.root_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        assert process.stdout is not None
        for line in process.stdout:
            self._log(job_id, line.rstrip(), on_log)
        exit_code = process.wait()
        self.database.finish_job(job_id, exit_code)
        self._log(job_id, f"完成：{channel.name}，退出码 {exit_code}", on_log)
        return exit_code

    def download_many(
        self,
        channels: Iterable[Channel],
        media_type: str = "video",
        on_log: LogCallback | None = None,
    ) -> dict[str, int]:
        results = {}
        for channel in channels:
            if not channel.enabled:
                self._plain_log(f"跳过未启用频道：{channel.name}", on_log)
                continue
            results[channel.name] = self.download_channel(channel, media_type, on_log)
        return results

    def _log(self, job_id: int, line: str, on_log: LogCallback | None) -> None:
        self.database.append_log(job_id, line)
        self._plain_log(line, on_log)

    @staticmethod
    def _plain_log(line: str, on_log: LogCallback | None) -> None:
        if on_log:
            on_log(line)
