const state = {
  config: {},
  channels: [],
  jobs: [],
  selectedChannel: -1,
  selectedJob: null,
  lastLogId: 0,
  logTimer: null,
  draggingWindow: false,
  dragFrame: 0,
  notifiedJobs: new Set(),
};

const panels = {
  dashboard: "任务控制台",
  channels: "频道管理",
  batch: "批量下载",
  settings: "常用设置",
};

const Notification = {
  success(config) {
    openNotification("success", config);
  },
  error(config) {
    openNotification("error", config);
  },
  warning(config) {
    openNotification("warning", config);
  },
  info(config) {
    openNotification("info", config);
  },
};

async function callWindowApi(method) {
  if (!window.pywebview || !window.pywebview.api || !window.pywebview.api[method]) {
    setRuntime("窗口 API 不可用", "请通过 run_webview.py 在 WebView2 窗口中打开");
    return null;
  }
  try {
    return await window.pywebview.api[method]();
  } catch (error) {
    setRuntime("窗口操作失败", error.message);
    return null;
  }
}

async function callWindowApiWithArgs(method, ...args) {
  if (!window.pywebview || !window.pywebview.api || !window.pywebview.api[method]) {
    return null;
  }
  try {
    return await window.pywebview.api[method](...args);
  } catch (error) {
    setRuntime("窗口操作失败", error.message);
    return null;
  }
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `请求失败：${response.status}`);
  }
  return response.json();
}

async function loadStatus() {
  setRuntime("连接中", "正在读取本地 API");
  const data = await api("/api/status");
  state.config = data.config;
  state.channels = data.channels;
  renderStats();
  renderSettings();
  renderChannels();
  await loadJobs();
  renderRuntimeDetails();
  setRuntime("就绪", "配置、频道和任务已同步");
}

async function loadJobs() {
  state.jobs = await api("/api/jobs");
  renderJobs();
  renderRuntimeDetails();
}

function setRuntime(status, hint) {
  document.getElementById("runtimeStatus").textContent = status;
  document.getElementById("runtimeHint").textContent = hint;
  const dot = document.getElementById("runtimeDot");
  if (dot) {
    dot.className = `runtime-dot ${status.includes("失败") ? "failed" : status.includes("运行") || status.includes("连接") ? "running" : "ready"}`;
  }
}

function renderStats() {
  renderRuntimeDetails();
}

function renderRuntimeDetails() {
  const enabled = state.channels.filter((channel) => channel.enabled).length;
  const active = state.jobs.filter((job) => job.status === "running" || job.status === "queued").length;
  const configText = `${state.config.max_height || 1080}P / ${String(state.config.audio_format || "m4a").toUpperCase()} / ${state.config.proxy ? "代理已启用" : "直连"}`;
  const enabledNode = document.getElementById("runtimeEnabledChannels");
  const activeNode = document.getElementById("runtimeActiveJobs");
  const configNode = document.getElementById("runtimeConfig");
  if (enabledNode) enabledNode.textContent = enabled;
  if (activeNode) activeNode.textContent = active;
  if (configNode) configNode.textContent = configText;
  renderDashboardProgress();
}

function renderDashboardProgress() {
  const activeJobs = state.jobs.filter((job) => job.status === "running" || job.status === "queued");
  const latestJob = activeJobs[0];
  if (!latestJob) {
    resetDashboardProgress();
    return;
  }
  const progress = latestJob?.progress || {};
  const isSingle = progress.mode === "single";
  const percent = Number(progress.percent || 0);
  const total = Number(progress.total || 0);
  const completed = Number(progress.completed || 0);
  const remaining = Number(progress.remaining || Math.max(total - completed, 0));
  const title = document.getElementById("progressTitle");
  const summary = document.getElementById("progressSummary");
  const eyebrow = document.getElementById("progressEyebrow");
  const bar = document.getElementById("heroProgressBar");

  const jobName = latestJob.channel_name || `任务 #${latestJob.id}`;
  const status = statusLabel(latestJob.status);
  eyebrow.textContent = `${status} · ${progress.label || "任务进度"}`;
  title.textContent = jobName;
  bar.style.width = `${Math.max(0, Math.min(100, percent))}%`;

  if (isSingle) {
    summary.textContent = `单个视频下载进度 ${formatPercent(percent)}。`;
    setProgressMetrics(1, completed, percent);
    return;
  }

  summary.textContent = `等待下载 ${remaining} 个，已完成 ${completed} / ${total || "解析中"}，总进度 ${formatPercent(percent)}。`;
  setProgressMetrics(total, completed, percent);
}

function resetDashboardProgress() {
  document.getElementById("progressEyebrow").textContent = "等待任务";
  document.getElementById("progressTitle").textContent = "还没有正在运行的下载";
  document.getElementById("progressSummary").textContent = "开始任务后，这里会显示等待下载数量、已完成数量和总进度。";
  document.getElementById("heroProgressBar").style.width = "0%";
  setProgressMetrics(0, 0, 0);
}

function setProgressMetrics(total, completed, percent) {
  document.getElementById("progressTotal").textContent = total || 0;
  document.getElementById("progressCompleted").textContent = completed || 0;
  document.getElementById("progressPercent").textContent = formatPercent(percent);
}

function formatPercent(value) {
  const number = Number(value || 0);
  return `${number % 1 === 0 ? number.toFixed(0) : number.toFixed(1)}%`;
}

function openNotification(type, config) {
  const data = typeof config === "string" ? { message: config } : config;
  const duration = data.duration ?? 3;
  const position = data.position || "top";
  let root = document.querySelector(".notification-root");
  if (!root) {
    root = document.createElement("div");
    root.className = "notification-root";
    document.body.appendChild(root);
  }
  root.dataset.position = position;
  const item = document.createElement("div");
  item.className = `notification-card ${type}`;
  item.innerHTML = `
    <strong>${escapeHtml(data.message || "")}</strong>
    ${data.description ? `<p>${escapeHtml(data.description)}</p>` : ""}
  `;
  root.appendChild(item);
  if (duration > 0) {
    setTimeout(() => {
      item.classList.add("leaving");
      setTimeout(() => item.remove(), 240);
    }, duration * 1000);
  }
}

function notifyJobFinished(job) {
  if (!job || state.notifiedJobs.has(job.id) || job.status === "running" || job.status === "queued") return;
  state.notifiedJobs.add(job.id);
  const title = job.channel_name || `任务 #${job.id}`;
  if (job.status === "success") {
    Notification.success({
      message: "下载完成",
      description: `${title} 已完成。`,
      position: "top",
      duration: 3,
    });
  } else if (job.status === "failed") {
    Notification.error({
      message: "下载失败",
      description: `${title} 失败，请查看错误日志。`,
      position: "top",
      duration: 3,
    });
  }
}

function openHelpModal(title, body) {
  const modal = document.getElementById("helpModal");
  document.getElementById("helpModalTitle").textContent = title;
  document.getElementById("helpModalBody").textContent = body;
  modal.hidden = false;
}

function closeHelpModal() {
  document.getElementById("helpModal").hidden = true;
}

function renderSettings() {
  setFieldValue("playlistStart", state.config.playlist_start || "");
  setFieldValue("playlistEnd", state.config.playlist_end || "");
  setFieldValue("dateAfter", state.config.date_after || "");
  setFieldValue("maxDownloads", state.config.max_downloads || "");
  setFieldChecked("ignoreErrors", state.config.ignore_errors);
  setFieldValue("maxHeight", String(state.config.max_height || 1080));
  setFieldValue("mergeFormat", state.config.merge_format || "mp4");
  setFieldChecked("embedThumbnail", state.config.embed_thumbnail);
  setFieldChecked("writeThumbnail", state.config.write_thumbnail);
  setFieldChecked("embedMetadata", state.config.embed_metadata);
  setFieldChecked("writeSubs", state.config.write_subs);
  setFieldChecked("writeAutoSubs", state.config.write_auto_subs);
  setFieldValue("subLangs", state.config.sub_langs || "zh-Hans,zh,en");
  setFieldValue("audioFormat", state.config.audio_format || "m4a");
  setFieldValue("ytdlpPath", state.config.ytdlp_path || "");
  setFieldChecked("forceIpv4", state.config.force_ipv4);
  setFieldValue("retries", state.config.retries ?? 10);
  setFieldValue("fragmentRetries", state.config.fragment_retries ?? 10);
  setFieldValue("concurrentFragments", state.config.concurrent_fragments ?? 1);
  setFieldValue("cookiesFromBrowser", state.config.cookies_from_browser || "");
  setFieldValue("cookiesFile", state.config.cookies_file || "");
  setFieldValue("jsRuntimes", state.config.js_runtimes || "");
  setFieldValue("cookieTestUrl", document.getElementById("cookieTestUrl").value || "https://www.youtube.com/@YouTube/videos");
  setFieldValue("cookieExportPath", document.getElementById("cookieExportPath").value || "data\\youtube-cookies.txt");
  setFieldValue("proxy", state.config.proxy || "");
  setFieldValue("rateLimit", state.config.rate_limit || "");
  setFieldValue("sleepRequests", state.config.sleep_requests ?? 0);
  setFieldValue("downloadDir", state.config.download_dir || "");
  setFieldValue("archiveFile", state.config.archive_file || "");
  setFieldValue("databaseDir", state.config.database_dir || "");
  setFieldValue("extraArgs", Array.isArray(state.config.extra_args) ? state.config.extra_args.join(" ") : state.config.extra_args || "");
}

function setFieldValue(id, value) {
  document.getElementById(id).value = value;
}

function setFieldChecked(id, value) {
  document.getElementById(id).checked = Boolean(value);
}

function numberField(id, fallback) {
  const value = document.getElementById(id).value;
  return value === "" ? fallback : Number(value);
}

function renderChannels() {
  const keyword = document.getElementById("channelSearch").value.trim().toLowerCase();
  const list = document.getElementById("channelList");
  list.innerHTML = "";
  state.channels.forEach((channel, index) => {
    const haystack = `${channel.name} ${channel.url} ${channel.note}`.toLowerCase();
    if (keyword && !haystack.includes(keyword)) return;
    const row = document.createElement("div");
    row.className = `channel-row${index === state.selectedChannel ? " selected" : ""}`;
    row.dataset.index = index;
    row.innerHTML = `
      <input type="checkbox" ${channel.enabled ? "checked" : ""} aria-label="启用频道" />
      <input type="text" value="${escapeHtml(channel.name)}" aria-label="频道名称" />
      <input type="url" value="${escapeHtml(channel.url)}" aria-label="频道链接" />
      <input type="text" value="${escapeHtml(channel.note || "")}" aria-label="频道备注" />
    `;
    const [enabled, name, url, note] = row.querySelectorAll("input");
    row.addEventListener("click", () => {
      state.selectedChannel = index;
      renderChannels();
    });
    enabled.addEventListener("change", () => {
      state.channels[index].enabled = enabled.checked;
    });
    name.addEventListener("input", () => {
      state.channels[index].name = name.value;
    });
    url.addEventListener("input", () => {
      state.channels[index].url = url.value;
    });
    note.addEventListener("input", () => {
      state.channels[index].note = note.value;
    });
    list.appendChild(row);
  });
}

function renderJobs() {
  const list = document.getElementById("jobList");
  list.innerHTML = "";
  if (!state.jobs.length) {
    list.innerHTML = `<div class="job-row"><div><div class="job-name">暂无任务</div><div class="job-meta">启动下载后会显示在这里</div></div></div>`;
    renderDashboardProgress();
    return;
  }
  state.jobs.forEach((job) => {
    const progress = job.progress || {};
    const percent = formatPercent(progress.percent || 0);
    const progressText =
      progress.mode === "batch"
        ? `${progress.completed || 0}/${progress.total || "?"} · ${percent}`
        : percent;
    const row = document.createElement("div");
    row.className = `job-row${state.selectedJob === job.id ? " selected" : ""}`;
    row.innerHTML = `
      <div>
        <div class="job-name">${escapeHtml(job.channel_name || `任务 ${job.id}`)}</div>
        <div class="job-meta">#${job.id} · ${escapeHtml(job.started_at || "")} · ${escapeHtml(progressText)}</div>
      </div>
      <div class="job-actions">
        <span class="status-pill ${job.status}">${statusLabel(job.status)}</span>
        <button class="job-delete-button" type="button" ${job.status === "running" ? "disabled" : ""} aria-label="删除任务">删除</button>
      </div>
    `;
    row.addEventListener("click", () => selectJob(job.id));
    row.querySelector(".job-delete-button").addEventListener("click", (event) => {
      event.stopPropagation();
      deleteJob(job.id);
    });
    list.appendChild(row);
  });
  renderDashboardProgress();
}

function statusLabel(status) {
  return {
    running: "运行中",
    success: "完成",
    failed: "失败",
    queued: "排队",
  }[status] || status;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function saveConfig() {
  const payload = {
    playlist_start: document.getElementById("playlistStart").value,
    playlist_end: document.getElementById("playlistEnd").value,
    date_after: document.getElementById("dateAfter").value,
    max_downloads: document.getElementById("maxDownloads").value,
    ignore_errors: document.getElementById("ignoreErrors").checked,
    max_height: Number(document.getElementById("maxHeight").value),
    merge_format: document.getElementById("mergeFormat").value,
    embed_thumbnail: document.getElementById("embedThumbnail").checked,
    write_thumbnail: document.getElementById("writeThumbnail").checked,
    embed_metadata: document.getElementById("embedMetadata").checked,
    write_subs: document.getElementById("writeSubs").checked,
    write_auto_subs: document.getElementById("writeAutoSubs").checked,
    sub_langs: document.getElementById("subLangs").value,
    audio_format: document.getElementById("audioFormat").value,
    ytdlp_path: document.getElementById("ytdlpPath").value,
    force_ipv4: document.getElementById("forceIpv4").checked,
    retries: numberField("retries", 10),
    fragment_retries: numberField("fragmentRetries", 10),
    concurrent_fragments: numberField("concurrentFragments", 1),
    cookies_from_browser: document.getElementById("cookiesFromBrowser").value,
    cookies_file: document.getElementById("cookiesFile").value,
    js_runtimes: document.getElementById("jsRuntimes").value,
    proxy: document.getElementById("proxy").value,
    rate_limit: document.getElementById("rateLimit").value,
    sleep_requests: numberField("sleepRequests", 0),
    download_dir: document.getElementById("downloadDir").value,
    archive_file: document.getElementById("archiveFile").value,
    database_dir: document.getElementById("databaseDir").value,
    extra_args: document.getElementById("extraArgs").value.split(/\s+/).filter(Boolean),
  };
  state.config = await api("/api/config", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
  renderStats();
  renderSettings();
  setRuntime("已保存", "新下载任务将使用最新设置");
}

async function saveChannels() {
  state.channels = await api("/api/channels", {
    method: "PUT",
    body: JSON.stringify(state.channels),
  });
  renderChannels();
  renderStats();
  setRuntime("已保存", "频道列表已更新");
}

function setCookieToolResult(result, ok = null) {
  const box = document.getElementById("cookieToolResult");
  box.classList.toggle("ok", ok === true);
  box.classList.toggle("failed", ok === false);
  box.textContent = result;
}

function cookieToolPayload() {
  return {
    url: document.getElementById("cookieTestUrl").value.trim() || "https://www.youtube.com/@YouTube/videos",
    output_path: document.getElementById("cookieExportPath").value.trim() || "data\\youtube-cookies.txt",
  };
}

async function runCookieTool(endpoint, label) {
  const testButton = document.getElementById("testCookiesButton");
  const exportButton = document.getElementById("exportCookiesButton");
  testButton.disabled = true;
  exportButton.disabled = true;
  setCookieToolResult(`${label}中，请等待 yt-dlp 返回结果...`);
  try {
    await saveConfig();
    const data = await api(endpoint, {
      method: "POST",
      body: JSON.stringify(cookieToolPayload()),
    });
    if (data.config) {
      state.config = data.config;
      renderSettings();
      renderStats();
    }
    const output = data.output ? `\n\n${data.output}` : "";
    setCookieToolResult(`${data.summary}${output}`, Boolean(data.ok));
    setRuntime(data.ok ? "Cookies 可用" : "Cookies 检测失败", data.summary);
  } catch (error) {
    setCookieToolResult(error.message, false);
    setRuntime("Cookies 操作失败", error.message);
  } finally {
    testButton.disabled = false;
    exportButton.disabled = false;
  }
}

function testCookies() {
  return runCookieTool("/api/cookies/test", "检测 Cookies");
}

function exportCookies() {
  return runCookieTool("/api/cookies/export", "导出 Cookies");
}

async function autoFixJsRuntime() {
  setCookieToolResult("正在查找 deno/node 运行时...");
  try {
    const data = await api("/api/js-runtime/auto-config", { method: "POST" });
    if (data.config) {
      state.config = data.config;
      renderSettings();
    }
    setCookieToolResult(data.summary, Boolean(data.ok));
    setRuntime(data.ok ? "JS 运行时已配置" : "需要安装 JS 运行时", data.summary);
  } catch (error) {
    setCookieToolResult(error.message, false);
    setRuntime("自动修复失败", error.message);
  }
}

async function openInternalLogin() {
  const platform = detectLoginPlatform();
  const result = await callWindowApiWithArgs("open_login_window", platform);
  setRuntime(result?.status === "ok" ? "登录窗口已打开" : "登录窗口不可用", result?.message || "请在弹出的窗口完成登录");
}

async function saveInternalLoginCookies() {
  const platform = detectLoginPlatform();
  const result = await callWindowApiWithArgs("save_login_cookies", platform);
  if (!result || result.status !== "ok") {
    setCookieToolResult(result?.message || "无法从内部登录窗口读取 Cookies。", false);
    return;
  }
  setFieldValue("cookiesFile", result.cookies_file);
  setFieldValue("cookiesFromBrowser", "");
  await saveConfig();
  setCookieToolResult(`已保存 ${platform} Cookies：${result.cookies_file}`, true);
}

function detectLoginPlatform() {
  return "youtube";
}

function buildTaskPayload(dryRun = false) {
  const sourceType = document.getElementById("sourceType").value;
  let url = document.getElementById("taskUrl").value.trim();
  let name = document.getElementById("taskName").value.trim();
  if (sourceType === "all_channels") {
    const firstEnabled = state.channels.find((channel) => channel.enabled);
    url = firstEnabled?.url || "";
    name = "全部启用频道";
  }
  return {
    source_type: sourceType,
    media_type: document.getElementById("mediaType").value,
    url,
    name,
    dry_run: dryRun,
  };
}

function buildBatchPayload(dryRun = false) {
  return {
    source_type: "batch_urls",
    media_type: document.getElementById("mediaType").value,
    url: document.getElementById("batchUrls").value.trim(),
    name: "批量下载",
    dry_run: dryRun,
  };
}

async function startDownload(dryRun = false) {
  const payload = buildTaskPayload(dryRun);
  if (!payload.url) {
    setRuntime("缺少链接", "请输入链接或选择频道");
    return;
  }
  if (payload.source_type === "all_channels") {
    const enabledChannels = state.channels.filter((channel) => channel.enabled);
    const created = [];
    for (const channel of enabledChannels) {
      const data = await api("/api/download", {
        method: "POST",
        body: JSON.stringify({
          ...payload,
          source_type: "channel",
          url: channel.url,
          name: channel.name,
        }),
      });
      created.push(data.job_id);
    }
    setRuntime(dryRun ? "批量测试任务已创建" : "批量下载任务已启动", `共 ${created.length} 个任务`);
    Notification.info({
      message: dryRun ? "批量测试任务已创建" : "批量下载任务已启动",
      description: `共 ${created.length} 个任务。`,
      position: "top",
      duration: 3,
    });
    await loadJobs();
    if (created.length) selectJob(created[created.length - 1]);
    return;
  }
  const data = await api("/api/download", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  setRuntime(dryRun ? "测试任务已创建" : "下载任务已启动", `任务 #${data.job_id}`);
  Notification.info({
    message: dryRun ? "测试任务已创建" : "下载任务已启动",
    description: `任务 #${data.job_id} 已加入队列。`,
    position: "top",
    duration: 3,
  });
  await loadJobs();
  renderRuntimeDetails();
  selectJob(data.job_id);
}

async function startBatchDownload(dryRun = false) {
  const payload = buildBatchPayload(dryRun);
  if (!payload.url) {
    setRuntime("缺少链接", "请在批量下载框中粘贴单视频链接，每行一个");
    return;
  }
  const data = await api("/api/download", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  setRuntime(dryRun ? "批量测试任务已创建" : "批量下载任务已启动", `共 ${data.job_ids?.length || 0} 个任务`);
  Notification.info({
    message: dryRun ? "批量测试任务已创建" : "批量下载任务已启动",
    description: `共 ${data.job_ids?.length || 0} 个任务。`,
    position: "top",
    duration: 3,
  });
  await loadJobs();
  if (data.job_id) selectJob(data.job_id);
}

async function selectJob(jobId) {
  state.selectedJob = jobId;
  state.lastLogId = 0;
  document.getElementById("activeJobTitle").textContent = `任务 #${jobId}`;
  document.getElementById("jobLog").textContent = "当前没有错误。";
  renderJobs();
  await pollLogs();
  if (state.logTimer) clearInterval(state.logTimer);
  state.logTimer = setInterval(pollLogs, 1800);
}

async function pollLogs() {
  if (!state.selectedJob) return;
  const rows = await api(`/api/jobs/${state.selectedJob}/logs?after_id=${state.lastLogId}`);
  const log = document.getElementById("jobLog");
  if (!rows.length && log.textContent.trim() === "") {
    log.textContent = "当前没有错误。";
  }
  rows.forEach((row) => {
    state.lastLogId = Math.max(state.lastLogId, row.id);
    if (log.textContent.trim() === "当前没有错误。") {
      log.textContent = "";
    }
    log.textContent += `${row.created_at}  ${row.line}\n`;
  });
  log.scrollTop = log.scrollHeight;
  const job = await api(`/api/jobs/${state.selectedJob}`);
  const index = state.jobs.findIndex((item) => item.id === job.id);
  if (index >= 0) {
    state.jobs[index] = job;
  }
  notifyJobFinished(job);
  if (job.status !== "running" && state.logTimer) {
    clearInterval(state.logTimer);
    state.logTimer = null;
    await loadJobs();
  }
  renderRuntimeDetails();
}

async function deleteJob(jobId) {
  try {
    await api(`/api/jobs/${jobId}`, { method: "DELETE" });
    if (state.selectedJob === jobId) {
      state.selectedJob = null;
      state.lastLogId = 0;
      document.getElementById("activeJobTitle").textContent = "未选择任务";
      document.getElementById("jobLog").textContent = "选择任务后只显示错误情况。";
    }
    await loadJobs();
    setRuntime("任务已删除", `任务 #${jobId} 已从历史记录移除`);
  } catch (error) {
    setRuntime("删除失败", error.message);
  }
}

async function copyQqNumber() {
  const button = document.getElementById("copyQqButton");
  const value = button.dataset.copy;
  try {
    if (navigator.clipboard) {
      await navigator.clipboard.writeText(value);
    } else {
      const input = document.createElement("textarea");
      input.value = value;
      input.setAttribute("readonly", "readonly");
      input.style.position = "fixed";
      input.style.opacity = "0";
      document.body.appendChild(input);
      input.select();
      document.execCommand("copy");
      input.remove();
    }
    button.textContent = "已复制";
    setTimeout(() => {
      button.textContent = value;
    }, 1200);
  } catch (error) {
    setRuntime("复制失败", "请手动复制 QQ 号码");
  }
}

function switchPanel(name) {
  document.querySelectorAll(".nav-item").forEach((button) => {
    button.classList.toggle("active", button.dataset.panel === name);
  });
  document.querySelectorAll(".panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `panel-${name}`);
  });
  document.getElementById("panelTitle").textContent = panels[name];
}

function addChannel() {
  state.channels.push({
    name: "新频道",
    url: "https://www.youtube.com/@example/videos",
    enabled: true,
    note: "",
  });
  state.selectedChannel = state.channels.length - 1;
  renderChannels();
}

function deleteChannel() {
  if (state.selectedChannel < 0) return;
  state.channels.splice(state.selectedChannel, 1);
  state.selectedChannel = Math.min(state.selectedChannel, state.channels.length - 1);
  renderChannels();
}

function moveChannel(offset) {
  const index = state.selectedChannel;
  const next = index + offset;
  if (index < 0 || next < 0 || next >= state.channels.length) return;
  [state.channels[index], state.channels[next]] = [state.channels[next], state.channels[index]];
  state.selectedChannel = next;
  renderChannels();
}

function fillSelectedChannel() {
  const channel = state.channels[state.selectedChannel] || state.channels.find((item) => item.enabled);
  if (!channel) return;
  document.getElementById("sourceType").value = "channel";
  document.getElementById("taskUrl").value = channel.url;
  document.getElementById("taskName").value = channel.name;
  document.getElementById("taskUrl").disabled = false;
  setRuntime("已填入频道", channel.name);
}

function bindTitlebarDrag() {
  const dragZone = document.querySelector(".window-drag-zone");
  if (!dragZone) return;

  dragZone.addEventListener("pointerdown", async (event) => {
    if (event.button !== 0) return;
    state.draggingWindow = true;
    dragZone.setPointerCapture(event.pointerId);
    await callWindowApiWithArgs("start_drag", Math.round(event.screenX), Math.round(event.screenY));
  });

  dragZone.addEventListener("pointermove", (event) => {
    if (!state.draggingWindow) return;
    if (state.dragFrame) cancelAnimationFrame(state.dragFrame);
    state.dragFrame = requestAnimationFrame(() => {
      callWindowApiWithArgs("drag_to", Math.round(event.screenX), Math.round(event.screenY));
      state.dragFrame = 0;
    });
  });

  const endDrag = async (event) => {
    if (!state.draggingWindow) return;
    state.draggingWindow = false;
    if (state.dragFrame) {
      cancelAnimationFrame(state.dragFrame);
      state.dragFrame = 0;
    }
    if (dragZone.hasPointerCapture(event.pointerId)) {
      dragZone.releasePointerCapture(event.pointerId);
    }
    await callWindowApiWithArgs("end_drag");
  };

  dragZone.addEventListener("pointerup", endDrag);
  dragZone.addEventListener("pointercancel", endDrag);
  dragZone.addEventListener("lostpointercapture", () => {
    if (state.draggingWindow) {
      state.draggingWindow = false;
      callWindowApiWithArgs("end_drag");
    }
  });
}

function bindEvents() {
  document.querySelectorAll(".nav-item").forEach((button) => {
    button.addEventListener("click", () => switchPanel(button.dataset.panel));
  });
  document.getElementById("refreshButton").addEventListener("click", loadStatus);
  document.getElementById("startDownloadButton").addEventListener("click", () => startDownload(false));
  document.getElementById("dryRunButton").addEventListener("click", () => startDownload(true));
  document.getElementById("startBatchButton").addEventListener("click", () => startBatchDownload(false));
  document.getElementById("dryRunBatchButton").addEventListener("click", () => startBatchDownload(true));
  document.getElementById("fillChannelButton").addEventListener("click", fillSelectedChannel);
  document.getElementById("refreshJobsButton").addEventListener("click", loadJobs);
  document.getElementById("addChannelButton").addEventListener("click", addChannel);
  document.getElementById("deleteChannelButton").addEventListener("click", deleteChannel);
  document.getElementById("moveUpButton").addEventListener("click", () => moveChannel(-1));
  document.getElementById("moveDownButton").addEventListener("click", () => moveChannel(1));
  document.getElementById("saveChannelsButton").addEventListener("click", saveChannels);
  document.getElementById("saveConfigButton").addEventListener("click", saveConfig);
  document.getElementById("testCookiesButton").addEventListener("click", testCookies);
  document.getElementById("exportCookiesButton").addEventListener("click", exportCookies);
  document.getElementById("autoFixJsButton").addEventListener("click", autoFixJsRuntime);
  document.getElementById("openLoginButton").addEventListener("click", openInternalLogin);
  document.getElementById("saveLoginCookiesButton").addEventListener("click", saveInternalLoginCookies);
  document.getElementById("copyQqButton").addEventListener("click", copyQqNumber);
  document.querySelectorAll(".help-icon-button").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.preventDefault();
      openHelpModal(button.dataset.helpTitle || "说明", button.dataset.helpBody || "");
    });
  });
  document.getElementById("helpModalClose").addEventListener("click", closeHelpModal);
  document.getElementById("helpModalOk").addEventListener("click", closeHelpModal);
  document.getElementById("helpModal").addEventListener("click", (event) => {
    if (event.target.id === "helpModal") closeHelpModal();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !document.getElementById("helpModal").hidden) closeHelpModal();
  });
  document.querySelectorAll(".project-card a").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      callWindowApiWithArgs("open_external_url", link.href);
    });
  });
  document.getElementById("channelSearch").addEventListener("input", renderChannels);
  document.getElementById("sourceType").addEventListener("change", () => {
    const sourceType = document.getElementById("sourceType").value;
    document.getElementById("taskUrl").disabled = sourceType === "all_channels";
  });
  document.getElementById("windowMinimize").addEventListener("click", () => callWindowApi("minimize"));
  document.getElementById("windowMaximize").addEventListener("click", async () => {
    const result = await callWindowApi("toggle_maximize");
    if (result) {
      document.body.classList.toggle("is-maximized", Boolean(result.maximized));
    }
  });
  document.getElementById("windowClose").addEventListener("click", () => callWindowApi("close"));
  bindTitlebarDrag();
}

bindEvents();
loadStatus().catch((error) => {
  setRuntime("连接失败", error.message);
});
