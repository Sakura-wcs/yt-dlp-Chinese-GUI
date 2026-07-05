# web 目录说明

本目录存放 WebView 的中文前端界面。

## 当前结构

- `index.html`：WebView 入口页面。
- `assets/styles.css`：界面样式。
- `assets/app.js`：调用本地 FastAPI 接口并更新页面状态。
- `assets/ui/`：从 `E:\Backup\音乐\UI` 复制来的图片、SVG 和 items PNG。

## 维护规则

- 页面文案保持中文。
- 前端只调用 `/api/*` 接口，不直接读写本地文件。
- 无边框窗口控制通过 `window.pywebview.api` 调用 `WindowBridge`，不要在前端伪造最小化、最大化或关闭状态。
- 这里是无需构建的正式 WebView 版本；如果后续接入 React 组件库，再新增独立构建流程。
