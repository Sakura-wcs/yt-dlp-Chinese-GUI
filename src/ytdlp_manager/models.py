from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Channel:
    name: str
    url: str
    enabled: bool = True
    note: str = ""


@dataclass(frozen=True)
class DownloadRequest:
    source_type: str
    media_type: str
    url: str
    name: str = ""
    output_folder: str = ""


@dataclass
class AppConfig:
    root_dir: Path
    ytdlp_path: Path
    download_dir: Path
    archive_file: Path
    database_path: Path
    database_dir: Path | None = None
    max_height: int = 1080
    merge_format: str = "mp4"
    audio_format: str = "m4a"
    force_ipv4: bool = True
    embed_thumbnail: bool = True
    embed_metadata: bool = True
    ignore_errors: bool = True
    write_subs: bool = False
    write_auto_subs: bool = False
    write_thumbnail: bool = False
    sub_langs: str = "zh-Hans,zh,en"
    cookies_from_browser: str = ""
    cookies_file: Path | None = None
    js_runtimes: str = ""
    proxy: str = ""
    rate_limit: str = ""
    sleep_requests: int = 0
    retries: int = 10
    fragment_retries: int = 10
    playlist_start: str = ""
    playlist_end: str = ""
    date_after: str = ""
    max_downloads: str = ""
    concurrent_fragments: int = 1
    extra_args: list[str] = field(default_factory=list)
