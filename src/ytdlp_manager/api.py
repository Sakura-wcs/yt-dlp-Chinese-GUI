from __future__ import annotations

import subprocess
import threading
import re
import shutil
from dataclasses import fields, replace
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import (
    choose_database_path,
    config_to_json,
    load_channels,
    load_config,
    resolve_path,
    save_channels,
    save_config,
)
from .database import DownloadDatabase
from .downloader import Downloader
from .models import AppConfig, Channel, DownloadRequest
from .ytdlp_command import build_ytdlp_command


SOURCE_TYPES = ["single_video", "playlist", "channel", "all_channels", "batch_urls"]
MEDIA_TYPES = ["video", "audio", "subtitles", "thumbnail"]


class ChannelPayload(BaseModel):
    name: str
    url: str
    enabled: bool = True
    note: str = ""


class DownloadRequestPayload(BaseModel):
    source_type: str
    media_type: str
    url: str
    name: str = ""
    dry_run: bool = False


class CookieActionPayload(BaseModel):
    url: str = "https://www.youtube.com/@YouTube/videos"
    output_path: str = "data\\youtube-cookies.txt"


def create_app(root_dir: Path | None = None) -> FastAPI:
    project_root = root_dir or Path(__file__).resolve().parents[2]
    web_dir = project_root / "web"
    app = FastAPI(title="yt-dlp 中文下载管理器 WebView")
    app.state.root_dir = project_root
    app.state.active_threads = {}
    app.state.database_factory = lambda: DownloadDatabase(load_config(project_root).database_path)

    @app.get("/api/status")
    def status() -> dict[str, Any]:
        config = load_config(project_root)
        channels = load_channels(project_root)
        return {
            "config": serialize_config(config),
            "channels": [serialize_channel(channel) for channel in channels],
            "source_types": SOURCE_TYPES,
            "media_types": MEDIA_TYPES,
        }

    @app.put("/api/config")
    def update_config(patch: dict[str, Any]) -> dict[str, Any]:
        config = load_config(project_root)
        updated = apply_config_patch(config, patch)
        save_config(updated)
        return serialize_config(updated)

    @app.post("/api/cookies/test")
    def test_cookies(payload: CookieActionPayload) -> dict[str, Any]:
        config = load_config(project_root)
        command = build_cookie_check_command(config, payload.url)
        result = run_cookie_command(config, command)
        return serialize_cookie_result(result, command)

    @app.post("/api/cookies/export")
    def export_cookies(payload: CookieActionPayload) -> dict[str, Any]:
        config = load_config(project_root)
        if not config.cookies_from_browser:
            raise HTTPException(status_code=400, detail="请先填写 Cookies 浏览器，例如 chrome:Profile 1")
        output_path = resolve_path(config.root_dir, payload.output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        command = build_cookie_export_command(config, payload.url, output_path)
        result = run_cookie_command(config, command)
        response = serialize_cookie_result(result, command)
        if result.returncode == 0:
            updated = replace(config, cookies_file=output_path)
            save_config(updated)
            response["config"] = serialize_config(updated)
            response["cookies_file"] = config_to_json(updated)["cookies_file"]
        return response

    @app.post("/api/js-runtime/auto-config")
    def auto_config_js_runtime() -> dict[str, Any]:
        config = load_config(project_root)
        runtime = find_js_runtime(project_root)
        if runtime:
            updated = replace(config, js_runtimes=runtime)
            save_config(updated)
            return {
                "ok": True,
                "summary": f"已自动配置 JavaScript 运行时：{runtime}",
                "config": serialize_config(updated),
            }
        return {
            "ok": False,
            "summary": "未找到 deno 或 node。请安装 Deno，或把 deno.exe/node.exe 放到 bin 目录后再次点击自动修复。",
        }

    @app.put("/api/channels")
    def replace_channels(payload: list[ChannelPayload]) -> list[dict[str, Any]]:
        channels = [
            Channel(
                name=item.name.strip(),
                url=item.url.strip(),
                enabled=item.enabled,
                note=item.note.strip(),
            )
            for item in payload
            if item.name.strip() and item.url.strip()
        ]
        save_channels(project_root, channels)
        return [serialize_channel(channel) for channel in channels]

    @app.post("/api/download")
    def start_download(payload: DownloadRequestPayload) -> dict[str, Any]:
        if payload.source_type == "batch_urls":
            return start_batch_download(payload)
        request = validate_download_payload(payload)
        config = load_config(project_root)
        database = DownloadDatabase(config.database_path)
        database.init()
        command = build_ytdlp_command(config, request)
        channel = Channel(request.name or request.url, request.url, True, request.source_type)
        job_id = database.start_job(channel, command)
        if payload.dry_run:
            database.append_log(job_id, "DRY RUN: " + " ".join(command))
            database.finish_job(job_id, 0)
            return {"job_id": job_id, "status": "queued", "dry_run": True}

        thread = threading.Thread(
            target=run_download_job,
            args=(project_root, request, job_id),
            name=f"download-job-{job_id}",
            daemon=True,
        )
        app.state.active_threads[job_id] = thread
        thread.start()
        return {"job_id": job_id, "status": "queued", "dry_run": False}

    def start_batch_download(payload: DownloadRequestPayload) -> dict[str, Any]:
        urls = [line.strip() for line in payload.url.splitlines() if line.strip()]
        if not urls:
            raise HTTPException(status_code=400, detail="批量下载链接不能为空")
        created = []
        for index, url in enumerate(urls, start=1):
            request = DownloadRequest(
                source_type="single_video",
                media_type=payload.media_type,
                url=url,
                name=f"批量下载 {index}",
                output_folder="批量下载",
            )
            config = load_config(project_root)
            database = DownloadDatabase(config.database_path)
            database.init()
            command = build_ytdlp_command(config, request)
            channel = Channel(request.name, request.url, True, "batch_urls")
            job_id = database.start_job(channel, command)
            created.append(job_id)
            if payload.dry_run:
                database.append_log(job_id, "DRY RUN: " + " ".join(command))
                database.finish_job(job_id, 0)
                continue
            thread = threading.Thread(
                target=run_download_job,
                args=(project_root, request, job_id),
                name=f"download-job-{job_id}",
                daemon=True,
            )
            app.state.active_threads[job_id] = thread
            thread.start()
        return {"job_id": created[-1], "job_ids": created, "status": "queued", "dry_run": payload.dry_run}

    @app.get("/api/jobs")
    def list_jobs() -> list[dict[str, Any]]:
        database = DownloadDatabase(load_config(project_root).database_path)
        database.init()
        reconcile_running_jobs(database, app.state.active_threads)
        return [serialize_job(row, database.job_logs(row["id"], 0, 500)) for row in database.recent_jobs(50)]

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: int) -> dict[str, Any]:
        database = DownloadDatabase(load_config(project_root).database_path)
        database.init()
        reconcile_running_jobs(database, app.state.active_threads)
        row = database.get_job(job_id)
        if row is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        return serialize_job(row, database.job_logs(job_id, 0, 1000))

    @app.get("/api/jobs/{job_id}/logs")
    def get_logs(job_id: int, after_id: int = 0) -> list[dict[str, Any]]:
        database = DownloadDatabase(load_config(project_root).database_path)
        database.init()
        reconcile_running_jobs(database, app.state.active_threads)
        return [serialize_log(row, line) for row, line in readable_error_log_rows(database.job_logs(job_id, after_id))]

    @app.delete("/api/jobs/{job_id}")
    def delete_job(job_id: int) -> dict[str, Any]:
        database = DownloadDatabase(load_config(project_root).database_path)
        database.init()
        row = database.get_job(job_id)
        if row is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        if row["status"] == "running":
            raise HTTPException(status_code=409, detail="任务正在运行，不能删除")
        return {"deleted": database.delete_job(job_id), "job_id": job_id}

    if web_dir.exists():
        assets_dir = web_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/")
        def index() -> FileResponse:
            return FileResponse(web_dir / "index.html")

    return app


def validate_download_payload(payload: DownloadRequestPayload) -> DownloadRequest:
    if payload.source_type not in SOURCE_TYPES:
        raise HTTPException(status_code=400, detail="未知下载模式")
    if payload.media_type not in MEDIA_TYPES:
        raise HTTPException(status_code=400, detail="未知内容类型")
    request = DownloadRequest(
        source_type=payload.source_type,
        media_type=payload.media_type,
        url=payload.url.strip(),
        name=payload.name.strip(),
    )
    if not request.url:
        raise HTTPException(status_code=400, detail="链接不能为空")
    return request


def run_download_job(project_root: Path, request: DownloadRequest, precreated_job_id: int) -> None:
    config = load_config(project_root)
    database = DownloadDatabase(config.database_path)
    database.init()
    command = build_ytdlp_command(config, request)
    database.append_log(precreated_job_id, "开始下载：" + (request.name or request.url))
    database.append_log(precreated_job_id, "命令：" + " ".join(command))
    try:
        downloader = Downloader(config, database)
        # Downloader creates its own job record. For the Web API job we preserve
        # progress by streaming subprocess output into the precreated job.
        run_process_for_existing_job(downloader, request, precreated_job_id)
    except Exception as exc:
        database.append_log(precreated_job_id, f"任务异常：{exc}")
        database.finish_job(precreated_job_id, 1)


def run_process_for_existing_job(downloader: Downloader, request: DownloadRequest, job_id: int) -> None:
    import subprocess

    config = downloader.config
    database = downloader.database
    config.download_dir.mkdir(parents=True, exist_ok=True)
    config.archive_file.parent.mkdir(parents=True, exist_ok=True)
    config.archive_file.touch(exist_ok=True)
    command = build_ytdlp_command(config, request)
    process = subprocess.Popen(
        command,
        cwd=config.root_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert process.stdout is not None
    for line in process.stdout:
        database.append_log(job_id, line.rstrip())
    database.finish_job(job_id, process.wait())


def reconcile_running_jobs(database: DownloadDatabase, active_threads: dict[int, threading.Thread]) -> None:
    for row in database.recent_jobs(100):
        if row["status"] != "running":
            continue
        thread = active_threads.get(row["id"])
        if thread is not None and thread.is_alive():
            continue
        active_threads.pop(row["id"], None)
        database.fail_running_job(row["id"])


def build_cookie_check_command(config: AppConfig, url: str) -> list[str]:
    command = [str(config.ytdlp_path)]
    add_cookie_source_options(command, config)
    command.extend(["--simulate", "--skip-download", "--playlist-items", "1", url])
    return command


def build_cookie_export_command(config: AppConfig, url: str, output_path: Path) -> list[str]:
    command = [str(config.ytdlp_path)]
    if config.js_runtimes:
        command.extend(["--js-runtimes", config.js_runtimes])
    command.extend(["--cookies-from-browser", config.cookies_from_browser])
    command.extend(["--cookies", str(output_path)])
    command.extend(["--simulate", "--skip-download", "--playlist-items", "1", url])
    return command


def find_js_runtime(project_root: Path) -> str:
    candidates = [
        project_root / "bin" / "deno.exe",
        project_root / "bin" / "node.exe",
    ]
    for path in candidates:
        if path.exists():
            name = "deno" if path.name.lower().startswith("deno") else "node"
            return f"{name}:{path}"
    for name in ["deno", "node"]:
        found = shutil.which(name)
        if found:
            return f"{name}:{found}"
    return ""


def add_cookie_source_options(command: list[str], config: AppConfig) -> None:
    if config.js_runtimes:
        command.extend(["--js-runtimes", config.js_runtimes])
    if config.cookies_file:
        command.extend(["--cookies", str(config.cookies_file)])
    elif config.cookies_from_browser:
        command.extend(["--cookies-from-browser", config.cookies_from_browser])
    else:
        raise HTTPException(status_code=400, detail="请先填写 Cookies 文件或 Cookies 浏览器")


def run_cookie_command(config: AppConfig, command: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            cwd=config.root_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
    except subprocess.TimeoutExpired as exc:
        output = exc.stdout or "Cookies 检测超时，请确认浏览器已关闭或改用 Cookies 文件。"
        return subprocess.CompletedProcess(command, 124, output)


def serialize_cookie_result(result: subprocess.CompletedProcess[str], command: list[str]) -> dict[str, Any]:
    output = result.stdout or ""
    lines = [line for line in output.splitlines() if line.strip()]
    return {
        "ok": result.returncode == 0,
        "exit_code": result.returncode,
        "command": command,
        "summary": summarize_cookie_output(lines, result.returncode),
        "output": "\n".join(lines[-30:]),
    }


def summarize_cookie_output(lines: list[str], exit_code: int) -> str:
    if exit_code == 0:
        return "Cookies 可用，yt-dlp 已完成检测。"
    joined = "\n".join(lines)
    if "Could not copy Chrome cookie database" in joined:
        return "无法复制 Chrome Cookies 数据库。请完全关闭 Chrome 和后台进程，或改用导出的 Cookies 文件。"
    if "Failed to decrypt with DPAPI" in joined:
        return "Chrome Cookies 解密失败。请确认程序和 Chrome 使用同一个 Windows 用户运行；如果仍失败，建议关闭 Chrome 后使用“一键导出 Cookies”生成 Cookies 文件，再改用 Cookies 文件下载。"
    if "Sign in to confirm" in joined:
        return "YouTube 仍要求登录验证。请确认 cookies 来自已登录 YouTube 的浏览器用户。"
    if "No supported JavaScript runtime" in joined:
        return "缺少 JavaScript 运行时。请在设置中填写 deno 或 node 的运行时路径。"
    return f"Cookies 检测失败，退出码 {exit_code}。"


def serialize_channel(channel: Channel) -> dict[str, Any]:
    return {
        "name": channel.name,
        "url": channel.url,
        "enabled": channel.enabled,
        "note": channel.note,
    }


def serialize_job(row: Any, logs: list[Any] | None = None) -> dict[str, Any]:
    return {
        "id": row["id"],
        "channel_name": row["channel_name"],
        "status": row["status"],
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
        "exit_code": row["exit_code"],
        "command": row["command"] if "command" in row.keys() else "",
        "progress": parse_progress_from_logs([item["line"] for item in logs or []], row["status"]),
    }


def serialize_log(row: Any, line: str | None = None) -> dict[str, Any]:
    return {
        "id": row["id"],
        "line": line if line is not None else row["line"],
        "created_at": row["created_at"],
    }


def readable_error_log_rows(rows: list[Any]) -> list[tuple[Any, str]]:
    result = []
    for row in rows:
        translated = readable_error_log(row["line"])
        if translated:
            result.append((row, translated))
    return result


def readable_error_logs(lines: list[str]) -> list[str]:
    return [line for line in (readable_error_log(item) for item in lines) if line]


def readable_error_log(line: str) -> str | None:
    text = line.strip()
    if not is_error_log(text):
        return None
    if "No supported JavaScript runtime" in text:
        return "缺少 JavaScript 运行时：YouTube 解析可能不完整。请在设置里配置 deno 或 node 的 --js-runtimes。"
    if "Could not copy Chrome cookie database" in text:
        return "无法读取 Chrome Cookies：请完全关闭 Chrome 后重试，或先使用“一键导出 Cookies”生成 cookies 文件。"
    if "Failed to decrypt with DPAPI" in text:
        return "Chrome Cookies 解密失败：请确认当前程序和 Chrome 使用同一个 Windows 用户运行。若仍失败，请关闭 Chrome 后使用“一键导出 Cookies”生成文件，再在设置中改用 Cookies 文件。"
    if "Sign in to confirm" in text or "not a bot" in text:
        return "YouTube 要求登录验证：请配置已登录 YouTube 的 Cookies 文件，或使用正确的浏览器用户导出 Cookies。"
    if "Unsupported URL" in text:
        return "链接不受支持：请检查输入的 URL 是否完整，或确认 yt-dlp 支持该站点。"
    if "Private video" in text:
        return "视频不可访问：该视频可能是私密内容，需要对应账号权限和 Cookies。"
    if "Video unavailable" in text:
        return "视频不可用：该内容可能已删除、限制地区或需要登录。"
    if "HTTP Error 429" in text or "Too Many Requests" in text:
        return "请求过于频繁：YouTube 暂时限制访问。建议稍后重试，或降低并发和请求频率。"
    if "HTTP Error 403" in text:
        return "访问被拒绝：当前网络、Cookies 或地区权限无法获取该资源。"
    if "HTTP Error 404" in text:
        return "资源不存在：请检查链接是否正确。"
    cleaned = re.sub(r"^(ERROR|WARNING):\s*", "", text, flags=re.IGNORECASE)
    return f"yt-dlp 提示：{cleaned}"


def is_error_log(line: str) -> bool:
    return (
        line.startswith("ERROR:")
        or line.startswith("WARNING:")
        or "Traceback" in line
        or line.startswith("任务异常")
        or line.startswith("任务状态已恢复为失败")
    )


def parse_progress_from_logs(lines: list[str], status: str = "running") -> dict[str, Any]:
    total = 0
    current = 0
    completed = 0
    item_percent = 0.0
    waiting_label = "等待解析"

    for line in lines:
        total_match = re.search(r"Downloading\s+(\d+)\s+items", line, re.IGNORECASE)
        if total_match:
            total = max(total, int(total_match.group(1)))
            waiting_label = "等待下载"

        item_match = re.search(r"(?:item|video)\s+(\d+)\s+of\s+(\d+)", line, re.IGNORECASE)
        if item_match:
            current = max(current, int(item_match.group(1)))
            total = max(total, int(item_match.group(2)))
            completed = max(completed, max(current - 1, 0))
            item_percent = 0.0
            waiting_label = "下载中"

        percent_match = re.search(r"\[download\]\s+([0-9]+(?:\.[0-9]+)?)%", line)
        if percent_match:
            item_percent = max(0.0, min(100.0, float(percent_match.group(1))))
            waiting_label = "下载中"
            if item_percent >= 99.9 and current:
                completed = max(completed, current)

        if "has already been recorded in the archive" in line and total:
            completed = min(total, completed + 1)

        if "Finished downloading playlist" in line:
            completed = total or max(completed, current, 1)
            total = max(total, completed)
            item_percent = 100.0

    if status == "success":
        total = total or max(completed, current, 1)
        completed = total
        item_percent = 100.0
    elif status == "failed" and not total and not item_percent:
        waiting_label = "任务失败"

    if total > 1:
        overall = ((completed + (0 if completed >= total else item_percent / 100)) / total) * 100
        mode = "batch"
    else:
        overall = item_percent
        mode = "single"
        total = total or (1 if item_percent or status in {"success", "failed"} else 0)
        completed = 1 if status == "success" else (1 if item_percent >= 99.9 else 0)

    remaining = max(total - completed, 0)
    return {
        "mode": mode,
        "label": waiting_label,
        "total": total,
        "completed": completed,
        "remaining": remaining,
        "current": current,
        "percent": round(max(0.0, min(100.0, overall)), 1),
        "item_percent": round(item_percent, 1),
    }


def serialize_config(config: AppConfig) -> dict[str, Any]:
    return config_to_json(config)


def apply_config_patch(config: AppConfig, patch: dict[str, Any]) -> AppConfig:
    allowed = {field.name for field in fields(AppConfig)}
    values: dict[str, Any] = {}
    for key, value in patch.items():
        if key not in allowed or key in {"root_dir", "database_path"}:
            continue
        values[key] = normalize_config_value(config, key, value)

    if "database_dir" in values:
        values["database_path"] = choose_database_path(config.root_dir, values["database_dir"])
    return replace(config, **values)


def normalize_config_value(config: AppConfig, key: str, value: Any) -> Any:
    if key in {"ytdlp_path", "download_dir", "archive_file", "database_dir"}:
        return resolve_path(config.root_dir, str(value))
    if key == "cookies_file":
        text = str(value).strip()
        return resolve_path(config.root_dir, text) if text else None
    if key in {"max_height", "sleep_requests", "retries", "fragment_retries", "concurrent_fragments"}:
        return int(value)
    if key in {
        "force_ipv4",
        "embed_thumbnail",
        "embed_metadata",
        "ignore_errors",
        "write_subs",
        "write_auto_subs",
        "write_thumbnail",
    }:
        return bool(value)
    if key == "extra_args":
        if isinstance(value, list):
            return [str(item) for item in value]
        return str(value).split()
    return str(value)
