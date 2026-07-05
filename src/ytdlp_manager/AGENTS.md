# ytdlp_manager 包说明

本包是 WebView2 下载管理器的主逻辑。

## 模块职责

- `models.py`：数据模型，例如频道、下载请求、应用配置。
- `api.py`：FastAPI 本地接口，供 WebView 调用。
- `window_bridge.py`：pywebview 窗口 IPC，负责最小化、最大化/还原、关闭、标题栏拖拽和比例守护。
- `config.py`：配置和频道文件的加载、保存、路径解析。
- `ytdlp_command.py`：根据配置和下载模式生成 yt-dlp 命令。
- `database.py`：SQLite 初始化、频道同步、任务和日志记录。
- `downloader.py`：执行下载任务并写入日志。

## 维护规则

- UI 不直接拼接 yt-dlp 命令，只通过 API 构造配置和下载请求。
- 下载模式参数冲突应在 `ytdlp_command.py` 中解决。
- 设置修改后必须通过 `save_config` 保存，并让新任务读取最新配置。
- 不再加入其他桌面入口；桌面外壳统一由 `run_webview.py` 管理。
