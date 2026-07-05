from __future__ import annotations

from .models import AppConfig, DownloadRequest


def build_ytdlp_command(config: AppConfig, request: DownloadRequest) -> list[str]:
    cmd = [str(config.ytdlp_path)]
    add_global_options(cmd, config)
    add_output_options(cmd, config, request)
    add_media_options(cmd, config, request)
    add_scope_options(cmd, config, request)
    cmd.extend(config.extra_args)
    cmd.append(request.url)
    return cmd


def add_global_options(cmd: list[str], config: AppConfig) -> None:
    if config.force_ipv4:
        cmd.append("--force-ipv4")
    if config.ignore_errors:
        cmd.append("--ignore-errors")
    if config.embed_metadata:
        cmd.append("--embed-metadata")
    if config.js_runtimes:
        cmd.extend(["--js-runtimes", config.js_runtimes])
    if config.cookies_file:
        cmd.extend(["--cookies", str(config.cookies_file)])
    elif config.cookies_from_browser:
        cmd.extend(["--cookies-from-browser", config.cookies_from_browser])
    if config.proxy:
        cmd.extend(["--proxy", config.proxy])
    if config.rate_limit:
        cmd.extend(["--limit-rate", config.rate_limit])
    if config.sleep_requests > 0:
        cmd.extend(["--sleep-requests", str(config.sleep_requests)])
    if config.retries >= 0:
        cmd.extend(["--retries", str(config.retries)])
    if config.fragment_retries >= 0:
        cmd.extend(["--fragment-retries", str(config.fragment_retries)])
    if config.concurrent_fragments > 1:
        cmd.extend(["--concurrent-fragments", str(config.concurrent_fragments)])

    cmd.extend(["--download-archive", str(config.archive_file)])


def add_output_options(cmd: list[str], config: AppConfig, request: DownloadRequest) -> None:
    output_root = config.download_dir / request.output_folder if request.output_folder else config.download_dir / "%(uploader)s"
    cmd.extend(["-o", str(output_root / "%(title)s.%(ext)s")])


def add_media_options(cmd: list[str], config: AppConfig, request: DownloadRequest) -> None:
    if request.media_type == "audio":
        cmd.extend(["-f", "ba/b"])
        cmd.append("--extract-audio")
        cmd.extend(["--audio-format", config.audio_format])
        return

    if request.media_type == "subtitles":
        cmd.append("--skip-download")
        cmd.append("--write-subs")
        cmd.append("--write-auto-subs")
        cmd.extend(["--sub-langs", config.sub_langs])
        return

    if request.media_type == "thumbnail":
        cmd.append("--skip-download")
        cmd.append("--write-thumbnail")
        return

    cmd.extend(["--merge-output-format", config.merge_format])
    cmd.extend(["-f", f"bv*[height<={config.max_height}]+ba/b[height<={config.max_height}]"])
    if config.embed_thumbnail:
        cmd.append("--embed-thumbnail")
    if config.write_thumbnail:
        cmd.append("--write-thumbnail")
    if config.write_subs:
        cmd.append("--write-subs")
    if config.write_auto_subs:
        cmd.append("--write-auto-subs")
    if config.write_subs or config.write_auto_subs:
        cmd.extend(["--sub-langs", config.sub_langs])


def add_scope_options(cmd: list[str], config: AppConfig, request: DownloadRequest) -> None:
    if request.source_type in {"playlist", "channel", "all_channels"}:
        if config.playlist_start:
            cmd.extend(["--playlist-start", config.playlist_start])
        if config.playlist_end:
            cmd.extend(["--playlist-end", config.playlist_end])
    else:
        cmd.append("--no-playlist")

    if config.date_after:
        cmd.extend(["--dateafter", config.date_after])
    if config.max_downloads:
        cmd.extend(["--max-downloads", config.max_downloads])
