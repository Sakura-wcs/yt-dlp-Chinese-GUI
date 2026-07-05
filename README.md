# yt-dlp 中文下载管理器

一个面向 Windows 桌面的中文 `yt-dlp` 下载管理器。项目使用 WebView2 承载中文界面，后端通过 FastAPI、SQLite、pywebview 和 `yt-dlp.exe` 实现单视频、播放列表、频道批量下载、增量下载、任务记录、日志查看和常用下载参数配置。

> 许可说明：本项目源码公开，但采用非商业源码许可。允许个人学习、研究、修改和非商业使用，禁止任何商业用途。详见 [许可证](许可证)。

## 功能特点

- 中文 WebView2 桌面界面，无边框窗口，支持拖拽、最小化、最大化/还原和关闭。
- 支持单个视频、播放列表、单个频道和全部启用频道下载。
- 支持视频、仅音频、仅字幕、仅封面等下载模式。
- 使用 `--download-archive` 保持 yt-dlp 原生增量下载，避免重复下载。
- 使用 SQLite 记录频道、任务、日志和运行结果。
- 设置页支持配置 yt-dlp 路径、下载目录、清晰度、音频格式、代理、字幕、cookies、JavaScript 运行时、并发数和重试次数等参数。
- 支持检测 Cookies、导出浏览器 Cookies 文件，便于处理 YouTube 登录验证或风控提示。

## 界面预览

| 任务页面 | 频道管理 |
| --- | --- |
| <img src="docs/assets/previews/tasks.png" alt="任务页面" width="420"> | <img src="docs/assets/previews/channels.png" alt="频道管理" width="420"> |

| 批量下载 | 设置页面 |
| --- | --- |
| <img src="docs/assets/previews/batch-download.png" alt="批量下载" width="420"> | <img src="docs/assets/previews/settings.png" alt="设置页面" width="420"> |

## 项目结构

```text
yt_dlp_Chinese_UI/
  bin/                    # 外部可执行文件，默认存放 yt-dlp.exe
  data/                   # 运行数据目录，发布时只保留目录说明
  downloads/              # 下载产物目录，发布时只保留目录说明
  docs/assets/            # README 使用的图片资源和界面预览图
  src/ytdlp_manager/      # WebView 后端、配置、数据库、命令生成、窗口桥接
  tests/                  # 自动化测试
  web/                    # 中文 WebView 前端和 UI 资产
  channels.example.json   # 频道配置示例
  config.example.json     # 应用配置示例
  run_webview.py          # 桌面版启动入口
  requirements-webview.txt
```

## 环境要求

- Windows 10/11。
- Python 3.10 或更高版本。
- Microsoft Edge WebView2 Runtime。Windows 11 通常已内置；如果无法打开窗口，请安装微软官方 WebView2 运行时。
- `yt-dlp.exe`。仓库的 `bin/` 目录默认用于存放该文件。

## 安装依赖

在项目根目录执行：

```powershell
python -m pip install -r requirements-webview.txt
```

如果你的系统同时安装了多个 Python 版本，可以改用：

```powershell
py -m pip install -r requirements-webview.txt
```

## 启动程序

克隆仓库后进入项目根目录：

```powershell
cd yt_dlp_Chinese_UI
```

启动桌面程序：

```powershell
python run_webview.py
```

## 首次使用建议

1. 打开程序后进入“设置”页面。
2. 确认 `yt-dlp.exe` 路径指向 `bin\yt-dlp.exe`，或改成你自己的 yt-dlp 路径。
3. 设置下载目录，默认可使用项目内的 `downloads` 目录。
4. 根据需要设置清晰度、音频格式、字幕、代理、并发和重试次数。
5. 如果下载 YouTube 内容遇到登录验证，请先配置 Cookies 或 JavaScript 运行时。

## 手动更新 yt-dlp.exe

本项目通过 `bin\yt-dlp.exe` 调用 yt-dlp。后续如果下载失败、网站规则变化、提示版本过旧，建议手动更新该文件。

### 方法一：直接替换文件

1. 打开 yt-dlp 官方发布页：[yt-dlp releases](https://github.com/yt-dlp/yt-dlp/releases)。
2. 下载最新版本的 `yt-dlp.exe`。
3. 关闭本程序，避免旧文件正在被占用。
4. 将下载到的新 `yt-dlp.exe` 复制到项目的 `bin` 目录。
5. 覆盖原来的 `bin\yt-dlp.exe`。
6. 重新启动程序。

### 方法二：使用命令行更新

如果 `bin\yt-dlp.exe` 可以正常运行，也可以在项目根目录执行：

```powershell
.\bin\yt-dlp.exe -U
```

如果该命令提示当前安装方式不支持自更新，请改用“方法一”手动下载并覆盖。

### 验证版本

更新后可以执行：

```powershell
.\bin\yt-dlp.exe --version
```

命令会输出当前 yt-dlp 版本号。建议遇到平台解析失败、下载参数异常或登录验证变化时，先更新 `yt-dlp.exe` 再重试。

## YouTube 验证与 Cookies

如果日志出现：

```text
No supported JavaScript runtime
```

可以在“设置 / 音频与 yt-dlp / JavaScript 运行时”填写 Deno 或 Node.js 路径，例如：

```text
deno:C:\tools\deno.exe
```

如果日志出现：

```text
Sign in to confirm you are not a bot
```

可以在“Cookies 浏览器”填写已登录 YouTube 的浏览器 profile，例如：

```text
chrome:Profile 1
```

设置页提供两个常用操作：

- `检测 Cookies`：不下载内容，只检测当前 cookies 配置是否可用。
- `导出 Cookies 文件`：从浏览器读取并保存到 `data\youtube-cookies.txt`，成功后自动切换为 cookies 文件。

如果提示无法复制 Chrome Cookies 数据库，请完全关闭 Chrome，并关闭 Chrome 的“关闭 Google Chrome 后继续运行后台应用”。

## 配置文件

仓库提供两个示例文件：

- `config.example.json`：应用配置模板。
- `channels.example.json`：频道列表模板。

本地运行时可以生成或维护：

- `config.json`
- `channels.json`

这两个文件通常包含本机路径或个人频道配置，默认不提交到仓库。

## 开发与测试

运行测试：

```powershell
python -m pytest
```

修改配置、命令生成、频道管理、WebView API 或窗口桥接逻辑后，建议至少运行完整测试一次。

## 使用边界

- 请遵守所在地区法律法规、目标平台服务条款和内容版权要求。
- 本项目只提供下载管理界面和 yt-dlp 调用封装，不对第三方平台内容的授权状态负责。
- 不建议把个人 Cookies、数据库、下载记录或下载产物提交到公开仓库。

## 赞赏支持

如果这个项目对你有帮助，可以通过下面的二维码支持作者继续维护。

<img src="docs/assets/qrW.jpg" alt="赞赏二维码" width="220">

## 许可证

本项目采用非商业源码许可协议发布：源码公开，允许个人学习和非商业使用，禁止商用。完整条款见 [LICENSE](LICENSE)。
