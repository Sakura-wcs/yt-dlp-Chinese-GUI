from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from .models import AppConfig, Channel


DEFAULT_CONFIG: dict[str, Any] = {
    "ytdlp_path": "bin\\yt-dlp.exe",
    "download_dir": "downloads",
    "archive_file": "data\\archive.txt",
    "database_dir": "data",
    "max_height": 1080,
    "merge_format": "mp4",
    "audio_format": "m4a",
    "force_ipv4": True,
    "embed_thumbnail": True,
    "embed_metadata": True,
    "ignore_errors": True,
    "write_subs": False,
    "write_auto_subs": False,
    "write_thumbnail": False,
    "sub_langs": "zh-Hans,zh,en",
    "cookies_from_browser": "",
    "cookies_file": "",
    "js_runtimes": "",
    "proxy": "",
    "rate_limit": "",
    "sleep_requests": 0,
    "retries": 10,
    "fragment_retries": 10,
    "playlist_start": "",
    "playlist_end": "",
    "date_after": "",
    "max_downloads": "",
    "concurrent_fragments": 1,
    "extra_args": [],
}


DEFAULT_CHANNELS: list[dict[str, Any]] = []


def ensure_demo_files(root_dir: Path) -> None:
    config_path = root_dir / "config.json"
    channels_path = root_dir / "channels.json"
    if not config_path.exists():
        config_path.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2), encoding="utf-8")
    if not channels_path.exists():
        channels_path.write_text(json.dumps(DEFAULT_CHANNELS, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_path(root_dir: Path, value: str | Path) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = root_dir / path
    return path.resolve()


def choose_database_path(root_dir: Path, database_dir: str | Path) -> Path:
    preferred = root_dir / "data"
    try:
        preferred.mkdir(parents=True, exist_ok=True)
        return preferred / "manager.db"
    except OSError:
        fallback = root_dir / "data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback / "manager.db"


def _read_json(path: Path, fallback: Any) -> Any:
    if not path.exists():
        return fallback
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return fallback


def load_config(root_dir: Path) -> AppConfig:
    ensure_demo_files(root_dir)
    data = DEFAULT_CONFIG | _read_json(root_dir / "config.json", {})
    ytdlp_path = resolve_path(root_dir, data["ytdlp_path"])
    if not ytdlp_path.exists():
        found = shutil.which("yt-dlp")
        if found:
            ytdlp_path = Path(found)

    database_dir = resolve_path(root_dir, data.get("database_dir") or "data")
    cookies_file = resolve_path(root_dir, data["cookies_file"]) if str(data.get("cookies_file", "")).strip() else None
    return AppConfig(
        root_dir=root_dir,
        ytdlp_path=ytdlp_path,
        download_dir=resolve_path(root_dir, data["download_dir"]),
        archive_file=resolve_path(root_dir, data["archive_file"]),
        database_path=choose_database_path(root_dir, database_dir),
        database_dir=database_dir,
        max_height=int(data["max_height"]),
        merge_format=str(data["merge_format"]),
        audio_format=str(data["audio_format"]),
        force_ipv4=bool(data["force_ipv4"]),
        embed_thumbnail=bool(data["embed_thumbnail"]),
        embed_metadata=bool(data["embed_metadata"]),
        ignore_errors=bool(data["ignore_errors"]),
        write_subs=bool(data["write_subs"]),
        write_auto_subs=bool(data["write_auto_subs"]),
        write_thumbnail=bool(data["write_thumbnail"]),
        sub_langs=str(data["sub_langs"]),
        cookies_from_browser=str(data["cookies_from_browser"]),
        cookies_file=cookies_file,
        js_runtimes=str(data["js_runtimes"]),
        proxy=str(data["proxy"]),
        rate_limit=str(data["rate_limit"]),
        sleep_requests=int(data["sleep_requests"]),
        retries=int(data["retries"]),
        fragment_retries=int(data["fragment_retries"]),
        playlist_start=str(data["playlist_start"]),
        playlist_end=str(data["playlist_end"]),
        date_after=str(data["date_after"]),
        max_downloads=str(data["max_downloads"]),
        concurrent_fragments=int(data["concurrent_fragments"]),
        extra_args=list(data.get("extra_args", [])),
    )


def config_to_json(config: AppConfig) -> dict[str, Any]:
    def rel_or_abs(path: Path) -> str:
        try:
            return str(path.resolve().relative_to(config.root_dir.resolve()))
        except ValueError:
            return str(path)

    return {
        "ytdlp_path": rel_or_abs(config.ytdlp_path),
        "download_dir": rel_or_abs(config.download_dir),
        "archive_file": rel_or_abs(config.archive_file),
        "database_dir": str(config.database_dir or config.database_path.parent),
        "max_height": config.max_height,
        "merge_format": config.merge_format,
        "audio_format": config.audio_format,
        "force_ipv4": config.force_ipv4,
        "embed_thumbnail": config.embed_thumbnail,
        "embed_metadata": config.embed_metadata,
        "ignore_errors": config.ignore_errors,
        "write_subs": config.write_subs,
        "write_auto_subs": config.write_auto_subs,
        "write_thumbnail": config.write_thumbnail,
        "sub_langs": config.sub_langs,
        "cookies_from_browser": config.cookies_from_browser,
        "cookies_file": rel_or_abs(config.cookies_file) if config.cookies_file else "",
        "js_runtimes": config.js_runtimes,
        "proxy": config.proxy,
        "rate_limit": config.rate_limit,
        "sleep_requests": config.sleep_requests,
        "retries": config.retries,
        "fragment_retries": config.fragment_retries,
        "playlist_start": config.playlist_start,
        "playlist_end": config.playlist_end,
        "date_after": config.date_after,
        "max_downloads": config.max_downloads,
        "concurrent_fragments": config.concurrent_fragments,
        "extra_args": config.extra_args,
    }


def save_config(config: AppConfig) -> None:
    config.root_dir.mkdir(parents=True, exist_ok=True)
    (config.root_dir / "config.json").write_text(
        json.dumps(config_to_json(config), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_channels(root_dir: Path) -> list[Channel]:
    ensure_demo_files(root_dir)
    rows = _read_json(root_dir / "channels.json", [])
    channels = []
    for row in rows:
        name = str(row.get("name", "")).strip()
        url = str(row.get("url", "")).strip()
        if name and url:
            channels.append(
                Channel(
                    name=name,
                    url=url,
                    enabled=bool(row.get("enabled", True)),
                    note=str(row.get("note", "")),
                )
            )
    return channels


def save_channels(root_dir: Path, channels: list[Channel]) -> None:
    root_dir.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "name": channel.name,
            "url": channel.url,
            "enabled": channel.enabled,
            "note": channel.note,
        }
        for channel in channels
    ]
    (root_dir / "channels.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
