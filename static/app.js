"use strict";

const API_KEY_PLACEHOLDER = "<API_KEY>";
const STORAGE_KEY = "hme-api-key";
const THEME_KEY = "hme-theme";
const MAIL_POLL_MS = 20000;

const $ = (id) => document.getElementById(id);

// Core elements
const statusEl = $("status");
const viewTitleEl = $("viewTitle");
const aliasCountSub = $("aliasCountSub");
const serverTimeChip = $("serverTimeChip");
const sidebar = $("sidebar");
const sidebarBackdrop = $("sidebarBackdrop");
const mobileMenuBtn = $("mobileMenuBtn");
const toastsEl = $("toasts");

// Nav badges
const navAliasBadge = $("navAliasBadge");
const navMailBadge = $("navMailBadge");

// Overview elements
const kpiSessionIcon = $("kpiSessionIcon");
const kpiSessionVal = $("kpiSessionVal");
const kpiSessionMeta = $("kpiSessionMeta");
const kpiAliasVal = $("kpiAliasVal");
const kpiAliasMeta = $("kpiAliasMeta");
const kpiMailVal = $("kpiMailVal");
const kpiMailMeta = $("kpiMailMeta");
const kpiTaskIcon = $("kpiTaskIcon");
const kpiTaskVal = $("kpiTaskVal");
const kpiTaskMeta = $("kpiTaskMeta");
const overviewAttentionEl = $("overviewAttention");
const overviewActivityEl = $("overviewActivity");

// Aliases elements
const tableEl = $("table");
const aliasSourceEl = $("aliasSource");
const aliasFilterInput = $("aliasFilterInput");
const aliasStatusFilter = $("aliasStatusFilter");
const aliasSortSelect = $("aliasSortSelect");
const aliasClearFiltersBtn = $("aliasClearFiltersBtn");
const aliasTabs = $("aliasTabs");
const aliasStatTotal = $("aliasStatTotal");
const aliasStatActive = $("aliasStatActive");
const aliasStatInactive = $("aliasStatInactive");
const aliasStatSelectedPill = $("aliasStatSelectedPill");
const aliasStatSelected = $("aliasStatSelected");
const aliasBatchBar = $("aliasBatchBar");
const aliasBatchCount = $("aliasBatchCount");
const aliasLastSyncLabel = $("aliasLastSyncLabel");
const aliasSessionBanner = $("aliasSessionBanner");
const aliasSessionBannerText = $("aliasSessionBannerText");
const aliasErrorBanner = $("aliasErrorBanner");
const aliasErrorBannerText = $("aliasErrorBannerText");

// Create Drawer elements
const createDrawerOverlay = $("createDrawerOverlay");
const createAliasForm = $("createAliasForm");
const createStepper = $("createStepper");
const createStep1 = $("createStep1");
const createStep2 = $("createStep2");
const createStep3 = $("createStep3");
const createPrevBtn = $("createPrevBtn");
const createNextBtn = $("createNextBtn");
const createConfirmBtn = $("createConfirmBtn");
const createDrawerCancelBtn = $("createDrawerCancelBtn");
const createDrawerFoot = $("createDrawerFoot");
const createErrorBox = $("createErrorBox");
const createErrorText = $("createErrorText");
const createSuccessBox = $("createSuccessBox");
const createResultAddr = $("createResultAddr");

// Inbox elements
const inboxGrid = $("inboxGrid");
const mailFolderSelect = $("mailFolderSelect");
const mailFolderRail = $("mailFolderRail");
const mailAliasSelect = $("mailAliasSelect");
const mailSearchInput = $("mailSearchInput");
const mailUnreadOnly = $("mailUnreadOnly");
const mailListEl = $("mailList");
const mailReaderEl = $("mailReader");
const mailSessionBanner = $("mailSessionBanner");
const mailSessionBannerText = $("mailSessionBannerText");

// Automation / Task elements
const autoAliasCountEl = $("autoAliasCount");
const autoActiveAliasCountEl = $("autoActiveAliasCount");
const autoTaskTotalCountEl = $("autoTaskTotalCount");
const autoTaskFailCountEl = $("autoTaskFailCount");
const autoKeepAliveBadgeEl = $("autoKeepAliveBadge");
const autoNextRunValEl = $("autoNextRunVal");
const autoIntervalValEl = $("autoIntervalVal");
const autoLastSuccessValEl = $("autoLastSuccessVal");
const autoWorkerValEl = $("autoWorkerVal");
const automationTaskListEl = $("automationTaskList");
const taskStatusFilter = $("taskStatusFilter");

// Session elements
const sessionIndicatorEl = $("sessionIndicator");
const sessionMiniStatusEl = $("sessionMiniStatus");
const sessionMiniEl = $("sessionMini");
const sessionDotEl = $("sessionDot");
const autoRefreshMiniEl = $("autoRefreshMini");
const sessionMailEl = $("sessionMail");
const sessionRequiredEl = $("sessionRequired");
const sessionDsidEl = $("sessionDsid");
const sessionHostEl = $("sessionHost");
const sessionRegionEl = $("sessionRegion");
const sessionSavedAtEl = $("sessionSavedAt");
const sessionSyncedAtEl = $("sessionSyncedAt");
const sessionStateEl = $("sessionState");
const autoRefreshEnabledEl = $("autoRefreshEnabled");
const autoRefreshIntervalEl = $("autoRefreshInterval");
const autoRefreshStatusEl = $("autoRefreshStatus");
const overallHealthBadge = $("overallHealthBadge");
const overallHealthMeta = $("overallHealthMeta");
const mgmtStatusBadge = $("mgmtStatusBadge");
const mgmtLastSuccess = $("mgmtLastSuccess");
const mgmtNextRefresh = $("mgmtNextRefresh");
const mgmtErrorCode = $("mgmtErrorCode");
const mgmtFailures = $("mgmtFailures");
const webStatusBadge = $("webStatusBadge");
const webLastValidated = $("webLastValidated");
const webNextRefresh = $("webNextRefresh");
const webErrorCode = $("webErrorCode");
const webMailCacheInfo = $("webMailCacheInfo");
const sessionTimelineEl = $("sessionTimeline");

// Builder elements
const responsePreviewEl = $("responsePreview");
const actualOutputEl = $("actualOutput");
const requestPreviewEl = $("requestPreview");
const curlOutputEl = $("curlOutput");
const methodBadge = $("methodBadge");
const endpointList = $("endpointList");
const pathParamRow = $("pathParamRow");
const pathParamSelect = $("pathParamSelect");
const pathParamText = $("pathParamText");

// Modals
const apiKeyModal = $("apiKeyModal");
const modalApiKeyInput = $("modalApiKeyInput");
const modalError = $("modalError");
const confirmModal = $("confirmModal");
const confirmTitle = $("confirmTitle");
const confirmMessage = $("confirmMessage");
const confirmDetail = $("confirmDetail");
const confirmOkBtn = $("confirmOkBtn");
const confirmCancelBtn = $("confirmCancelBtn");

const VIEW_TITLES = {
  overview: "总览",
  aliases: "隐私邮箱",
  inbox: "邮件",
  automation: "任务与保活",
  session: "主账号与 Session",
  builder: "API 调试"
};

// State
let aliasRows = [];
let aliasesLoadedOnce = false;
let aliasesLoading = false;
let lastAliasError = null;
let aliasSelectedIds = new Set();
let aliasSearchDebounced = "";
let aliasFilterTimer = null;

let lastSessionStatus = null;
let lastAliasSyncAt = null;
let lastSessionRefreshAt = null;
let lastAutoRefresh = null;
let autoRefreshCountdownTimer = null;
let serverTimeOffsetMs = 0;

let currentOperation = "list";
let currentView = "aliases";

let mailFolders = [];
let mailMessages = [];
let mailAllMessages = [];
let mailCacheFolder = null;
let mailCacheAt = null;
let mailTotal = null;
const mailDetailCache = new Map();
let mailAliasFilter = "";
let mailSearchKeyword = "";
let mailOnlyUnread = false;
let currentMailGuid = null;
let mailLastError = null;
let inboxLoadedOnce = false;
let mailPollTimer = null;
let mailFetchController = null;
let mailDetailController = null;
let mailReqSeq = 0;
let inboxInitPromise = null;
let inboxLoading = false;

let createStep = 1;
let createIdemKey = "";
let createLastAddress = "";
let createSubmitting = false;

let confirmResolver = null;
let serverTasks = [];
let tasksLoadedOnce = false;
const timelineEvents = [];
const taskEvents = [];

const operations = {
  health: { method: "GET", path: "/health", body: null, noAuth: true },
  status: { method: "GET", path: "/v1/session/status", body: null },
  refresh: { method: "POST", path: "/v1/session/refresh", body: null },
  autoRefreshStatus: { method: "GET", path: "/v1/auto-refresh/status", body: null },
  list: { method: "GET", path: "/v1/aliases?limit=50&offset=0", body: null },
  exportCsv: { method: "GET", path: "/v1/aliases/export.csv", body: null },
  create: { method: "POST", path: "/v1/aliases", body: { label: "注册邮箱", note: "" } },
  batch: { method: "POST", path: "/v1/aliases/batch", body: { ids: ["example123"], action: "disable" } },
  summary: { method: "GET", path: "/v1/aliases/{anonymousId}/summary", body: null },
  disable: { method: "POST", path: "/v1/aliases/{anonymousId}/disable", body: null },
  enable: { method: "POST", path: "/v1/aliases/{anonymousId}/enable", body: null },
  delete: { method: "POST", path: "/v1/aliases/{anonymousId}/delete", body: null },
  tasks: { method: "GET", path: "/v1/tasks?limit=50", body: null },
  taskDetail: { method: "GET", path: "/v1/tasks/{taskId}", body: null },
  mailFolders: { method: "GET", path: "/v1/mail/folders", body: null },
  mailMessages: { method: "GET", path: "/v1/mail/messages?limit=20&offset=0", body: null },
  mailMessage: { method: "GET", path: "/v1/mail/messages/{guid}", body: null }
};

const META = { service: "hme-manager", version: "1", requestId: null, server_time: "2026-12-31T00:00:00Z", next_cursor: null };
const responseExamples = {
  health: { ok: true, data: { status: "ok" }, error: null, meta: META },
  status: { ok: true, data: { account_id: "default", metadataDetected: true, region: "global", sessionValid: true, needsReauth: false, lastError: null, lastErrorCode: null, management: { status: "healthy" }, web: { status: "healthy" }, overall_status: "available" }, error: null, meta: META },
  refresh: { ok: true, data: { metadataDetected: true, sessionValid: true, needsReauth: false, overall_status: "available", hme: { selectedForwardTo: "user@example.com", aliasCount: 1 } }, error: null, meta: META },
  autoRefreshStatus: { ok: true, data: { enabled: true, intervalSeconds: 600, workerRunning: true, remainingSeconds: 540, server_time: "2026-12-31T00:00:00Z", next_run_at: "2026-12-31T00:09:00Z" }, error: null, meta: META },
  list: { ok: true, data: { aliases: [{ anonymousId: "abc123", hme: "example@icloud.com", label: "注册邮箱", note: "备注", isActive: true, lastReceivedAt: "2026-12-30T10:20:30Z", lastSyncedAt: "2026-12-31T00:00:00Z" }], items: [], total: 1, limit: 50, offset: 0 }, error: null, meta: META },
  exportCsv: { ok: true, data: "hme,label,note,forwardToEmail,origin,isActive\nexample@icloud.com,注册邮箱,,user@example.com,ON_DEMAND,true", error: null, meta: META },
  create: { ok: true, data: { anonymousId: "newalias123", hme: "new.alias@icloud.com", label: "注册邮箱", note: "", isActive: true, task_id: "task_0123456789abcdef" }, error: null, meta: META },
  batch: { ok: true, data: { action: "disable", results: [{ anonymousId: "example123", isActive: false }], failed: [], succeeded: 1, failedCount: 0 }, error: null, meta: META },
  summary: { ok: true, data: { anonymousId: "abc123", accountId: "default", hme: "example@icloud.com", label: "注册邮箱", note: "", isActive: true, createdAt: "2026-12-30T10:00:00Z", lastReceivedAt: null, lastSyncedAt: "2026-12-31T00:00:00Z", updatedAt: "2026-12-31T00:00:00Z" }, error: null, meta: META },
  disable: { ok: true, data: { anonymousId: "example123", isActive: false }, error: null, meta: META },
  enable: { ok: true, data: { anonymousId: "example123", isActive: true }, error: null, meta: META },
  delete: { ok: true, data: { anonymousId: "example123", deleted: true }, error: null, meta: META },
  tasks: { ok: true, data: [{ task_id: "task_0123456789abcdef", account_id: "default", task_type: "session_refresh", status: "success", attempts: 1, created_at: "2026-12-31T00:00:00Z", finished_at: "2026-12-31T00:00:02Z", error_code: null, error_message: null }], error: null, meta: META },
  taskDetail: { ok: true, data: { task_id: "task_0123456789abcdef", account_id: "default", task_type: "alias_create", status: "success", idempotency_key: "create-demo-001", attempts: 1, created_at: "2026-12-31T00:00:00Z", finished_at: "2026-12-31T00:00:03Z", error_code: null, error_message: null, payload: { label: "注册邮箱" }, result: { hme: "example@icloud.com" } }, error: null, meta: META },
  mailFolders: { ok: true, data: [{ guid: "folder-guid-1", name: "Inbox", role: "INBOX", unreadCount: 2, totalCount: 48 }], error: null, meta: META },
  mailMessages: { ok: true, data: { folder: "folder-guid-1", offset: 0, total: 48, messages: [{ guid: "message-guid-1", from: "OpenAI <noreply@openai.com>", to: "example.alias@icloud.com", subject: "Your verification code", date: "2026-12-31T02:00:00+00:00", snippet: "Your code is 123456", isRead: false }] }, error: null, meta: META },
  mailMessage: { ok: true, data: { guid: "message-guid-1", from: "OpenAI <noreply@openai.com>", to: "example.alias@icloud.com", subject: "Your verification code", date: "2026-12-31T02:00:00+00:00", snippet: "", isRead: true, textBody: "Your code is 123456", htmlBody: "", attachments: [] }, error: null, meta: META }
};

// ---------- SVG Icons ----------
const ICONS = {
  ok: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
  warn: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
  bad: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
  info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>',
  copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>'
};

const STATUS_KINDS = new Set(["ok", "warn", "bad", "muted", "info"]);

function normalizeStatusKind(kind, fallback = "info") {
  const value = String(kind || "").trim().toLowerCase();
  return STATUS_KINDS.has(value) ? value : fallback;
}

function setStatusBadge(el, kind, label) {
  if (!el) return;
  const safeKind = normalizeStatusKind(kind);
  el.className = `status-badge ${safeKind}`;
  const ico = ICONS[safeKind] || ICONS.info;
  el.innerHTML = `${ico}<span>${escapeHtml(label)}</span>`;
}

// ---------- Helpers ----------
function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}

function extractAliasRows(payloadData) {
  if (Array.isArray(payloadData)) return payloadData;
  if (payloadData && Array.isArray(payloadData.aliases)) return payloadData.aliases;
  if (payloadData && Array.isArray(payloadData.items)) return payloadData.items;
  return [];
}

function getStoredApiKey() { return localStorage.getItem(STORAGE_KEY) || ""; }
function setStoredApiKey(key) { localStorage.setItem(STORAGE_KEY, key); }
function readApiKey() { return getStoredApiKey(); }

function apiHeaders() {
  const key = readApiKey();
  if (!key) { showModal(); throw new Error("MISSING_API_KEY"); }
  return { "Content-Type": "application/json", "X-API-Key": key };
}

function serverNowMs() {
  return Date.now() + serverTimeOffsetMs;
}

function syncServerTime(meta) {
  if (!meta) return;
  const raw = meta.server_time || meta.serverTime;
  if (!raw) return;
  const parsed = Date.parse(raw);
  if (Number.isFinite(parsed)) {
    serverTimeOffsetMs = parsed - Date.now();
    if (serverTimeChip) {
      serverTimeChip.hidden = false;
      serverTimeChip.textContent = `服务器 ${new Date(parsed).toISOString().slice(11, 19)} UTC`;
    }
  }
}

function classifyError(errorObj) {
  const raw = String((errorObj && (errorObj.code || errorObj.message)) || errorObj || "").toLowerCase();
  if (raw.includes("session_expired") || raw.includes("http 401") || raw.includes("http 403") || raw.includes("http 421")) {
    return { code: "session_expired", label: "Session 已失效", action: "请前往「主账号与 Session」重新导入 Web Session。" };
  }
  if (raw.includes("session_missing") || raw.includes("session_invalid") || raw.includes("尚未导入") || raw.includes("config file not found")) {
    return { code: "session_invalid", label: "尚未导入 Session", action: "请先导入 Copy as cURL 或 HAR。" };
  }
  if (raw.includes("permission") || raw.includes("邮件权限") || raw.includes("郵件權限")) {
    return { code: "permission_denied", label: "权限不足", action: "请在 iCloud 网页打开一次「邮件」后重新导入。" };
  }
  if (raw.includes("rate_limit") || raw.includes("http 429")) {
    return { code: "rate_limited", label: "触发限流", action: "请稍候冷却时间结束再重试。" };
  }
  if (raw.includes("timeout") || raw.includes("aborted")) {
    return { code: "network_timeout", label: "请求超时", action: "请确认网络或稍后重试。" };
  }
  if (raw.includes("malformed")) {
    return { code: "malformed_import", label: "导入格式错误", action: "请确认粘贴的 cURL 或 HAR 内容完整。" };
  }
  if (raw.includes("502") || raw.includes("503") || raw.includes("unavailable") || raw.includes("icloud_error")) {
    return { code: "upstream_unavailable", label: "上游服务暂不可用", action: "请稍后重试。" };
  }
  if (raw.includes("storage_error")) {
    return { code: "storage_error", label: "本地存储写入失败", action: "上游可能已成功，请刷新列表确认。" };
  }
  return { code: "unknown", label: "操作失败", action: "请检查错误信息并重试。" };
}

function safeErrorInfo(errorObj) {
  return classifyError(errorObj);
}

function safeErrorText(errorObj, prefix = "") {
  const info = safeErrorInfo(errorObj);
  return `${prefix}${info.label}。${info.action}`;
}

function recordEvent(kind, title, detail = "") {
  timelineEvents.unshift({
    kind,
    title,
    detail: String(detail || "").slice(0, 180),
    at: new Date()
  });
  if (timelineEvents.length > 40) timelineEvents.length = 40;
  renderTimeline();
  renderOverview();
}

function recordTask(title, statusKind, statusLabel, detail = "") {
  taskEvents.unshift({
    id: `local_${Date.now().toString(36).slice(-5)}`,
    title,
    statusKind,
    statusLabel,
    detail: String(detail || "").slice(0, 180),
    at: new Date()
  });
  if (taskEvents.length > 30) taskEvents.length = 30;
  renderAutomationView();
}

// ---------- Status / Toast / Clipboard ----------
function setStatus(text) {
  if (statusEl) statusEl.textContent = text;
}

function toast(message, kind = "info") {
  setStatus(message);
  if (!toastsEl) return;
  const item = document.createElement("div");
  item.className = `toast ${normalizeStatusKind(kind)}`;
  item.textContent = message;
  toastsEl.appendChild(item);
  while (toastsEl.children.length > 4) toastsEl.removeChild(toastsEl.firstChild);
  window.setTimeout(() => {
    item.classList.add("leaving");
    window.setTimeout(() => item.remove(), 240);
  }, 3400);
}

async function copyText(text, label = "已复制") {
  if (!text) return false;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const scratch = document.createElement("textarea");
      scratch.value = text;
      scratch.style.position = "fixed";
      scratch.style.opacity = "0";
      document.body.appendChild(scratch);
      scratch.select();
      document.execCommand("copy");
      scratch.remove();
    }
    toast(`${label}：${text.length > 42 ? text.slice(0, 42) + "…" : text}`, "ok");
    return true;
  } catch (error) {
    toast("复制失败，请手动选中复制", "bad");
    return false;
  }
}

// ---------- Confirm Dialog ----------
function openConfirm({ title = "确认操作", message = "确定要执行此操作吗？", detail = "", okLabel = "确认", danger = true } = {}) {
  return new Promise((resolve) => {
    confirmResolver = resolve;
    confirmTitle.textContent = title;
    confirmMessage.textContent = message;
    if (detail) {
      confirmDetail.textContent = detail;
      confirmDetail.hidden = false;
    } else {
      confirmDetail.hidden = true;
    }
    confirmOkBtn.textContent = okLabel;
    confirmOkBtn.className = danger ? "danger-solid" : "primary";
    confirmModal.classList.remove("hidden");
    confirmOkBtn.focus();
  });
}

function closeConfirm(result) {
  if (confirmModal) confirmModal.classList.add("hidden");
  if (confirmResolver) {
    const resolve = confirmResolver;
    confirmResolver = null;
    resolve(Boolean(result));
  }
}

// ---------- Output (API Builder) ----------
function show(data, isError = false) {
  if (data && data.meta) syncServerTime(data.meta);
  setStatus(isError ? "发生错误" : "完成");
  if (isError) {
    toast(safeErrorText(data && data.error ? data.error : data), "bad");
  }
  showActualOutput(data);
}
function setResponseKind(actual) {
  const chip = $("responseKind");
  if (!chip) return;
  chip.textContent = actual ? "实际响应" : "响应示例";
  chip.classList.toggle("actual", actual);
}
function showActualOutput(data) {
  if (!actualOutputEl || !responsePreviewEl) return;
  actualOutputEl.textContent = JSON.stringify(data, null, 2);
  responsePreviewEl.hidden = true;
  actualOutputEl.hidden = false;
  setResponseKind(true);
}
function showResponseExample() {
  if (!actualOutputEl || !responsePreviewEl) return;
  responsePreviewEl.hidden = false;
  actualOutputEl.hidden = true;
  setResponseKind(false);
}

async function request(path, options = {}) {
  try {
    const response = await fetch(path, options);
    if (response.status === 401) { showModal(); return null; }
    const data = await response.json();
    if (!response.ok || data.ok === false) { show(data, true); return null; }
    show(data);
    return data;
  } catch (error) {
    if (error && error.name === "AbortError") return null;
    show({ ok: false, error: { code: safeErrorInfo(error).code } }, true);
    return null;
  }
}

// ---------- Mobile Sidebar Drawer ----------
function closeMobileSidebar() {
  if (sidebar) sidebar.classList.remove("open");
  if (sidebarBackdrop) sidebarBackdrop.classList.remove("open");
}
function toggleMobileSidebar() {
  if (!sidebar) return;
  const open = !sidebar.classList.contains("open");
  sidebar.classList.toggle("open", open);
  if (sidebarBackdrop) sidebarBackdrop.classList.toggle("open", open);
}

// ---------- View Switching ----------
function showView(name, options = {}) {
  currentView = VIEW_TITLES[name] ? name : "aliases";
  if (currentView === "inbox" && !options.preserveMailAliasFilter) {
    mailAliasFilter = "";
  }
  document.querySelectorAll(".view").forEach((view) => {
    view.hidden = view.id !== `view-${currentView}`;
  });
  document.querySelectorAll(".nav-item[data-view]").forEach((item) => {
    item.classList.toggle("active", item.dataset.view === currentView);
  });
  viewTitleEl.textContent = VIEW_TITLES[currentView];
  if (aliasCountSub) aliasCountSub.hidden = currentView !== "aliases";
  window.location.hash = currentView;
  closeMobileSidebar();

  if (currentView === "overview") { renderOverview(); loadTasks(); }
  if (currentView === "aliases") { renderAliases(); refreshAliasTable(false); }
  if (currentView === "session") { loadStatus(); loadAutoRefresh(); renderTimeline(); }
  if (currentView === "automation") { loadAutoRefresh(); loadTasks(); renderAutomationView(); }
  if (currentView === "inbox" && !inboxLoadedOnce) { void initInbox(); }
}

window.addEventListener("hashchange", () => {
  const view = (window.location.hash || "").replace("#", "");
  if (VIEW_TITLES[view] && view !== currentView) showView(view);
});

// ---------- Time formatting ----------
function formatSessionTime(value) {
  if (!value) return "未知";
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? "未知" : value.toLocaleString();
  if (typeof value === "string" && !/^\d+$/.test(value)) {
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
  }
  const date = new Date(Number(value) * 1000);
  return Number.isNaN(date.getTime()) ? "未知" : date.toLocaleString();
}

function yesNo(value) { return value ? "是" : "否"; }

function inferForwardTo(status) {
  if (status && status.hme && status.hme.selectedForwardTo) return status.hme.selectedForwardTo;
  const firstAlias = aliasRows.find((alias) => alias.forwardToEmail);
  return firstAlias ? firstAlias.forwardToEmail : "未知";
}

function regionLabel(status) {
  const region = status && status.region
    ? status.region
    : (status && status.metadata && status.metadata.host && status.metadata.host.endsWith(".icloud.com.cn") ? "china" : null);
  if (region === "china") return "中国大陆（icloud.com.cn）";
  if (region === "global") return "全球（icloud.com）";
  return status && status.metadata && status.metadata.host ? "全球（icloud.com）" : "未知";
}

// ---------- Session Info ----------
function renderSessionInfo(status = lastSessionStatus) {
  if (status && typeof status === "object") {
    const previous = lastSessionStatus || {};
    lastSessionStatus = {
      ...previous,
      ...status,
      metadata: { ...(previous.metadata || {}), ...(status.metadata || {}) },
      management: { ...(previous.management || {}), ...(status.management || {}) },
      web: { ...(previous.web || {}), ...(status.web || {}) }
    };
  } else {
    lastSessionStatus = lastSessionStatus || {};
  }
  const s = lastSessionStatus;
  const metadata = s.metadata || {};
  const hme = s.hme || {};
  const mgmt = s.management || null;
  const web = s.web || null;

  const hasMetadata = Boolean(s.metadataDetected || metadata.dsid);
  const hasSession = Boolean(s.persistedSession || s.sessionValid || (mgmt && mgmt.status === "healthy"));
  const hasApiKey = Boolean(readApiKey());
  const requiredOk = hasMetadata && hasSession && hasApiKey;
  const aliasCount = aliasRows.length || hme.aliasCount || 0;

  if (sessionMailEl) {
    sessionMailEl.textContent = inferForwardTo(s);
    sessionRequiredEl.textContent = `metadata ${yesNo(hasMetadata)} / session ${yesNo(hasSession)} / API key ${yesNo(hasApiKey)}`;
    sessionDsidEl.textContent = metadata.dsid || "未知";
    sessionHostEl.textContent = metadata.host || "未知";
    if (sessionRegionEl) sessionRegionEl.textContent = regionLabel(s);
    sessionSavedAtEl.textContent = formatSessionTime(s.lastSavedAt || s.configUpdatedAt);
    sessionSyncedAtEl.textContent = lastAliasSyncAt ? `${formatSessionTime(lastAliasSyncAt)} / ${aliasCount} 条` : `尚未同步 / ${aliasCount} 条`;
  }

  let stateText;
  let stateKind;
  if (s.needsReauth || (mgmt && mgmt.refresh_rejected)) {
    const info = safeErrorInfo(s.lastError || s.lastErrorCode || "session_expired");
    stateText = `${info.label}，${info.action}`;
    stateKind = "bad";
  } else if (s.sessionValid || (mgmt && mgmt.status === "healthy") || s.overall_status === "available") {
    const checkedAt = (mgmt && mgmt.last_success_at) || s.lastValidAt || s.lastRefreshAt || lastSessionRefreshAt;
    stateText = checkedAt ? `可用，最近刷新 ${formatSessionTime(checkedAt)}` : "可用";
    stateKind = "ok";
  } else if (requiredOk) {
    stateText = `已保存，尚未确认可用${s.lastRefreshAt ? "，最近检查 " + formatSessionTime(s.lastRefreshAt) : ""}`;
    stateKind = "warn";
  } else {
    stateText = "可能过期或数据不足，请导入或刷新 Session";
    stateKind = "warn";
  }

  if (sessionStateEl) sessionStateEl.textContent = stateText;

  // Sidebar indicator
  const sessionMiniText = `Session ${stateKind === "ok" ? "可用" : stateKind === "bad" ? "需重新导入" : "尚未确认"}`;
  if (sessionMiniEl) sessionMiniEl.textContent = sessionMiniText;
  if (sessionMiniStatusEl) {
    sessionMiniStatusEl.setAttribute("aria-label", sessionMiniText);
    sessionMiniStatusEl.title = sessionMiniText;
  }
  stateKind = normalizeStatusKind(stateKind, "warn");
  if (sessionDotEl) sessionDotEl.className = `dot ${stateKind}`;
  if (sessionIndicatorEl) sessionIndicatorEl.className = `session-indicator ${stateKind}`;

  // Dual-layer channel cards
  if (overallHealthBadge) {
    setStatusBadge(overallHealthBadge, stateKind, stateKind === "ok" ? "主账号整体可用" : stateKind === "bad" ? "需要重新导入" : "等待确认");
  }
  if (overallHealthMeta) {
    overallHealthMeta.textContent = inferForwardTo(s) !== "未知" ? `${inferForwardTo(s)} · ${regionLabel(s)}` : regionLabel(s);
  }

  // Management channel
  const mgmtKind = mgmt
    ? (mgmt.status === "healthy" ? "ok" : mgmt.refresh_rejected ? "bad" : "warn")
    : stateKind;
  const mgmtLabel = mgmt
    ? (mgmt.status === "healthy" ? "可用" : mgmt.refresh_rejected ? "已失效" : mgmt.status)
    : (stateKind === "ok" ? "可用" : stateKind === "bad" ? "需重新导入" : "未确认");
  setStatusBadge(mgmtStatusBadge, mgmtKind, mgmtLabel);
  if (mgmtLastSuccess) mgmtLastSuccess.textContent = formatSessionTime((mgmt && mgmt.last_success_at) || s.lastValidAt || s.lastRefreshAt);
  if (mgmtNextRefresh) {
    if (mgmt && mgmt.next_refresh_at) mgmtNextRefresh.textContent = formatSessionTime(mgmt.next_refresh_at);
    else if (lastAutoRefresh && lastAutoRefresh.enabled) mgmtNextRefresh.textContent = formatCountdown(secondsUntilNextRefresh(lastAutoRefresh));
    else mgmtNextRefresh.textContent = "自动刷新已关闭";
  }
  if (mgmtErrorCode) mgmtErrorCode.textContent = (mgmt && mgmt.last_error_code) || s.lastErrorCode || (s.lastError ? classifyError(s.lastError).code : "无");
  if (mgmtFailures) mgmtFailures.textContent = String((mgmt && mgmt.refresh_failures) || 0);

  // Web channel
  let webKind = "muted";
  let webLabel = "尚未验证";
  if (web && web.status) {
    webKind = web.status === "healthy" ? "ok" : web.status === "expired" ? "bad" : "warn";
    webLabel = web.status === "healthy" ? "可用" : web.status === "expired" ? "已失效" : web.status;
  } else if (mailLastError) {
    webKind = "bad";
    webLabel = "权限不足 / 失效";
  } else if (mailCacheAt) {
    webKind = "ok";
    webLabel = "可用";
  }
  setStatusBadge(webStatusBadge, webKind, webLabel);
  if (webLastValidated) webLastValidated.textContent = (web && web.last_validated_at) ? formatSessionTime(web.last_validated_at) : (mailCacheAt ? mailCacheAt.toLocaleString() : "未知");
  if (webNextRefresh) webNextRefresh.textContent = (web && web.next_refresh_at) ? formatSessionTime(web.next_refresh_at) : "按页面使用时验证";
  if (webErrorCode) webErrorCode.textContent = (web && web.last_error_code) || (mailLastError ? classifyError(mailLastError).code : "无");
  if (webMailCacheInfo) webMailCacheInfo.textContent = mailCacheAt ? `已缓存 ${mailAllMessages.length} 封（${mailCacheAt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}）` : "尚未加载";

  // Context banners in Aliases & Mail
  if (aliasSessionBanner) {
    aliasSessionBanner.hidden = stateKind !== "bad";
    if (stateKind === "bad" && aliasSessionBannerText) {
      aliasSessionBannerText.textContent = `${safeErrorText(s.lastError || s.lastErrorCode || "session_expired")} 以下显示缓存数据。`;
    }
  }
  if (mailSessionBanner) {
    const showMailWarn = stateKind === "bad" || Boolean(mailLastError);
    mailSessionBanner.hidden = !showMailWarn;
    if (showMailWarn && mailSessionBannerText) {
      mailSessionBannerText.textContent = mailLastError
        ? `${classifyError(mailLastError).label}：${classifyError(mailLastError).action}`
        : "Session 失效，后续邮件请求需要重新导入。";
    }
  }

  renderOverview();
}

// ---------- Auto Refresh ----------
function secondsUntilNextRefresh(config = lastAutoRefresh) {
  if (!config || !config.enabled) return null;
  const interval = Number(config.intervalSeconds || 600);
  if (config.nextRunAt) return Math.max(0, Math.ceil(Number(config.nextRunAt) - serverNowMs() / 1000));
  if (config.remainingSeconds !== null && config.remainingSeconds !== undefined) {
    const baseNow = Number(config.serverNow || serverNowMs() / 1000);
    return Math.max(0, Math.ceil(baseNow + Number(config.remainingSeconds || 0) - serverNowMs() / 1000));
  }
  const lastRun = Number(config.lastRunAt || config.lastSuccessAt || 0);
  return lastRun ? Math.max(0, Math.ceil(lastRun + interval - serverNowMs() / 1000)) : interval;
}
function formatCountdown(seconds) {
  if (seconds === null || seconds === undefined) return "已关闭";
  const s = Math.max(0, Number(seconds) || 0);
  if (s < 60) return `${s} 秒后`;
  if (s < 3600) return `${Math.round(s / 60)} 分钟后`;
  return `${Math.round(s / 3600)} 小时后`;
}
function updateAutoRefreshButton() {
  if (!lastAutoRefresh || !lastAutoRefresh.enabled) {
    setAutoRefreshMini("自动刷新 关闭", lastAutoRefresh && (lastAutoRefresh.disabledReason || lastAutoRefresh.lastError) ? "bad" : "warn");
    if (autoNextRunValEl) autoNextRunValEl.textContent = "已关闭";
    return;
  }
  const seconds = secondsUntilNextRefresh(lastAutoRefresh);
  const label = seconds <= 0 ? "执行中" : formatCountdown(seconds);
  setAutoRefreshMini(`自动刷新 ${label}`, seconds <= 0 ? "warn" : "ok");
  if (autoNextRunValEl) autoNextRunValEl.textContent = label;
  if (mgmtNextRefresh && !(lastSessionStatus && lastSessionStatus.management && lastSessionStatus.management.next_refresh_at)) {
    mgmtNextRefresh.textContent = label;
  }
  if (seconds <= 0 && !lastAutoRefresh._reloading) {
    lastAutoRefresh._reloading = true;
    window.setTimeout(async () => { await loadAutoRefresh(); if (lastAutoRefresh) lastAutoRefresh._reloading = false; }, 30000);
  }
}
function setAutoRefreshMini(text, stateKind) {
  if (!autoRefreshMiniEl) return;
  autoRefreshMiniEl.textContent = text;
  autoRefreshMiniEl.setAttribute("aria-label", text);
  autoRefreshMiniEl.title = text;
  autoRefreshMiniEl.classList.remove("ok", "warn", "bad");
  autoRefreshMiniEl.classList.add(stateKind);
}
function startAutoRefreshCountdown() {
  if (autoRefreshCountdownTimer !== null) window.clearInterval(autoRefreshCountdownTimer);
  autoRefreshCountdownTimer = window.setInterval(updateAutoRefreshButton, 1000);
  updateAutoRefreshButton();
}
function renderAutoRefresh(config = lastAutoRefresh) {
  lastAutoRefresh = config || lastAutoRefresh || {};
  const c = lastAutoRefresh;
  if (autoRefreshEnabledEl) {
    autoRefreshEnabledEl.checked = Boolean(c.enabled);
    autoRefreshIntervalEl.value = c.intervalSeconds || 600;
    const parts = [c.enabled ? `已启用，${formatCountdown(secondsUntilNextRefresh(c))}` : "已关闭"];
    if (c.workerRunning !== undefined) parts.push(`worker ${c.workerRunning ? "运行中" : "未运行"}`);
    if (c.lastSuccessAt || c.last_success_at) parts.push(`最近成功 ${formatSessionTime(c.lastSuccessAt || c.last_success_at)}`);
    if (c.disabledReason) parts.push(`关闭原因：${safeErrorInfo(c.disabledReason).label}`);
    else if (c.lastError || c.lastErrorCode) parts.push(`错误：${safeErrorInfo(c.lastError || c.lastErrorCode).label}`);
    autoRefreshStatusEl.textContent = parts.join(" · ");
  }
  renderAutomationView();
  startAutoRefreshCountdown();
  renderOverview();
}
async function loadAutoRefresh() {
  try {
    const response = await fetch("/v1/auto-refresh/status", { headers: apiHeaders() });
    if (response.status === 401) { showModal(); return null; }
    let data = await response.json();
    if (!response.ok || data.ok === false) {
      const fallback = await fetch("/v1/auto-refresh", { headers: apiHeaders() });
      if (fallback.status === 401) { showModal(); return null; }
      data = await fallback.json();
    }
    if (data && data.meta) syncServerTime(data.meta);
    if (data && data.ok && data.data) renderAutoRefresh(data.data);
    return data;
  } catch (error) {
    if (autoRefreshStatusEl) autoRefreshStatusEl.textContent = safeErrorText(error, "加载失败：");
    return null;
  }
}
async function saveAutoRefreshSettings() {
  const payload = { enabled: autoRefreshEnabledEl.checked, intervalSeconds: Math.max(300, Number(autoRefreshIntervalEl.value || 600)) };
  const data = await request("/v1/auto-refresh", { method: "POST", headers: apiHeaders(), body: JSON.stringify(payload) });
  if (data && data.data) {
    renderAutoRefresh(data.data);
    toast("自动刷新设置已保存", "ok");
    recordEvent("info", "更新自动刷新设置", `${payload.enabled ? "启用" : "关闭"} · 间隔 ${payload.intervalSeconds} 秒`);
    recordTask("更新保活设置", "ok", "已保存", `${payload.enabled ? "启用" : "关闭"} / ${payload.intervalSeconds}s`);
  }
  return data;
}
async function runAutoRefreshNow() {
  const data = await request("/v1/auto-refresh/run", { method: "POST", headers: apiHeaders(), body: "{}" });
  if (data && data.data) {
    if (data.data.autoRefresh) renderAutoRefresh(data.data.autoRefresh);
    if (data.data.session) renderSessionInfo(data.data.session);
    if (data.data.skipped) {
      toast("另一个刷新任务正在执行，本次已跳过", "warn");
      return data;
    }
    if (data.data.session && data.data.session.sessionValid) {
      recordEvent("ok", "手动执行保活成功", "Session 可用，列表已同步");
      recordTask("手动刷新 Session", "ok", "成功", "列表已同步");
      await refreshAliasTable(false);
      await loadTasks();
      toast("手动刷新成功，列表已同步", "ok");
    } else {
      recordEvent(
        "bad",
        "手动执行保活失败",
        safeErrorText((data.data.session && data.data.session.lastError) || "session_expired")
      );
      recordTask("手动刷新 Session", "bad", "失败", "请重新导入 Session");
      await loadTasks();
    }
  }
  return data;
}

// ---------- Background Tasks (GET /v1/tasks) ----------
function taskTypeLabel(taskType) {
  const map = {
    alias_create: "创建隐私邮箱",
    session_refresh: "Session 刷新保活",
    alias_enable: "启用隐私邮箱",
    alias_disable: "停用隐私邮箱",
    alias_delete: "删除隐私邮箱"
  };
  return map[taskType] || taskType || "后台任务";
}

function taskStatusMeta(status) {
  const s = String(status || "").toLowerCase();
  if (s === "success" || s === "succeeded" || s === "completed") return { kind: "ok", label: "成功" };
  if (s === "running" || s === "pending" || s === "queued") return { kind: "info", label: s === "running" ? "运行中" : "等待中" };
  if (s === "failed" || s === "error") return { kind: "bad", label: "失败" };
  if (s === "skipped") return { kind: "warn", label: "已跳过" };
  return { kind: "muted", label: status || "未知" };
}

async function loadTasks() {
  try {
    const status = taskStatusFilter ? taskStatusFilter.value : "";
    const qs = status ? `?limit=50&status=${encodeURIComponent(status)}` : "?limit=50";
    const response = await fetch(`/v1/tasks${qs}`, { headers: apiHeaders() });
    if (response.status === 401) { showModal(); return null; }
    const data = await response.json();
    if (data && data.meta) syncServerTime(data.meta);
    if (response.ok && data.ok && Array.isArray(data.data)) {
      serverTasks = data.data;
      tasksLoadedOnce = true;
      renderAutomationView();
      renderOverview();
    }
    return data;
  } catch (error) {
    tasksLoadedOnce = true;
    renderAutomationView();
    return null;
  }
}

// ---------- Overview View ----------
function renderOverview() {
  if (!kpiSessionVal) return;
  const s = lastSessionStatus || {};
  const activeCount = aliasRows.filter((a) => a.isActive).length;
  const inactiveCount = aliasRows.length - activeCount;
  const unreadCount = mailAllMessages.filter((m) => m.isRead === false).length;
  const todayStr = new Date().toDateString();
  const todayMailCount = mailAllMessages.filter((m) => m.date && new Date(m.date).toDateString() === todayStr).length;

  let sessKind = "warn";
  let sessText = "尚未检查";
  if (s.needsReauth) { sessKind = "bad"; sessText = "需重新导入"; }
  else if (s.sessionValid) { sessKind = "ok"; sessText = "可用"; }
  kpiSessionVal.textContent = sessText;
  kpiSessionIcon.className = `kpi-icon ${normalizeStatusKind(sessKind, "warn")}`;
  kpiSessionMeta.textContent = inferForwardTo(s) !== "未知" ? inferForwardTo(s) : "点击查看管理通道与 Web 状态";

  kpiAliasVal.textContent = aliasesLoadedOnce ? String(aliasRows.length) : "—";
  kpiAliasMeta.textContent = aliasesLoadedOnce ? `启用 ${activeCount} · 停用 ${inactiveCount}` : "加载中…";

  kpiMailVal.textContent = mailCacheAt ? `${unreadCount} 未读` : "—";
  kpiMailMeta.textContent = mailCacheAt ? `今日收件 ${todayMailCount} · 已缓存 ${mailAllMessages.length}` : "点击加载收件箱";

  if (lastAutoRefresh && lastAutoRefresh.enabled) {
    kpiTaskVal.textContent = "运行中";
    kpiTaskIcon.className = "kpi-icon ok";
    kpiTaskMeta.textContent = `下次刷新：${formatCountdown(secondsUntilNextRefresh(lastAutoRefresh))}`;
  } else {
    kpiTaskVal.textContent = lastAutoRefresh ? "已暂停" : "加载中";
    kpiTaskIcon.className = `kpi-icon ${lastAutoRefresh ? "warn" : "muted"}`;
    kpiTaskMeta.textContent = lastAutoRefresh && lastAutoRefresh.disabledReason
      ? safeErrorInfo(lastAutoRefresh.disabledReason).label
      : "点击管理保活与任务";
  }

  // Nav badges
  if (navAliasBadge) {
    navAliasBadge.hidden = !aliasesLoadedOnce || aliasRows.length === 0;
    navAliasBadge.textContent = String(aliasRows.length);
  }
  if (navMailBadge) {
    navMailBadge.hidden = unreadCount === 0;
    navMailBadge.textContent = String(unreadCount);
  }

  // Attention list
  const attention = [];
  if (s.needsReauth) {
    const info = safeErrorInfo(s.lastError || s.lastErrorCode || "session_expired");
    attention.push({
      kind: "bad",
      title: "主账号 Session 需要重新导入",
      desc: `${info.label}。${info.action}`,
      actionLabel: "重新导入",
      view: "session"
    });
  } else if (!s.persistedSession && !s.sessionValid) {
    attention.push({
      kind: "warn",
      title: "尚未导入或确认 Session",
      desc: "导入 Copy as cURL 或 HAR 后即可管理隐私邮箱与收件。",
      actionLabel: "前往导入",
      view: "session"
    });
  }
  if (mailLastError) {
    const info = classifyError(mailLastError);
    attention.push({
      kind: "warn",
      title: `邮件读取异常：${info.label}`,
      desc: info.action,
      actionLabel: "查看 Session",
      view: "session"
    });
  }
  if (lastAutoRefresh && !lastAutoRefresh.enabled && lastAutoRefresh.disabledReason) {
    attention.push({
      kind: "warn",
      title: "自动刷新保活已自动关闭",
      desc: safeErrorText(lastAutoRefresh.disabledReason),
      actionLabel: "前往设置",
      view: "session"
    });
  }

  if (!attention.length) {
    overviewAttentionEl.innerHTML = '<div class="empty-state" style="padding:28px 16px;">当前没有需要立即处理的事项。</div>';
  } else {
    overviewAttentionEl.innerHTML = attention.map((item) => `
      <div class="attention-item">
        <div class="attention-item-copy">
          <div class="attention-item-title">${escapeHtml(item.title)}</div>
          <div class="attention-item-desc">${escapeHtml(item.desc)}</div>
        </div>
        <button type="button" class="sm primary" data-jump-view="${item.view}">${escapeHtml(item.actionLabel)}</button>
      </div>`).join("");
  }

  // Activity feed
  const activity = timelineEvents.slice(0, 6);
  if (!activity.length) {
    overviewActivityEl.innerHTML = '<div class="empty-state" style="padding:28px 16px;">暂无活动记录。</div>';
  } else {
    overviewActivityEl.innerHTML = activity.map((ev) => `
      <div class="activity-item">
        <span class="activity-dot ${normalizeStatusKind(ev.kind, "info")}"></span>
        <div class="activity-copy">
          <div class="activity-title">${escapeHtml(ev.title)}</div>
          ${ev.detail ? `<div class="activity-sub">${escapeHtml(ev.detail)}</div>` : ""}
        </div>
        <span class="activity-time">${ev.at.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span>
      </div>`).join("");
  }
}

// ---------- Automation / Task Center View ----------
function renderAutomationView() {
  const activeCount = aliasRows.filter((a) => a.isActive).length;
  const failCount = serverTasks.filter((t) => String(t.status || "").toLowerCase() === "failed").length;
  if (autoAliasCountEl) autoAliasCountEl.textContent = aliasesLoadedOnce ? `${aliasRows.length} 个` : "—";
  if (autoActiveAliasCountEl) autoActiveAliasCountEl.textContent = aliasesLoadedOnce ? `${activeCount} 个` : "—";
  if (autoTaskTotalCountEl) autoTaskTotalCountEl.textContent = tasksLoadedOnce ? `${serverTasks.length} 条` : "—";
  if (autoTaskFailCountEl) autoTaskFailCountEl.textContent = tasksLoadedOnce ? `${failCount} 条` : "—";

  if (autoKeepAliveBadgeEl) {
    if (!lastAutoRefresh) setStatusBadge(autoKeepAliveBadgeEl, "muted", "加载中");
    else if (lastAutoRefresh.enabled) setStatusBadge(autoKeepAliveBadgeEl, "ok", "运行中");
    else setStatusBadge(autoKeepAliveBadgeEl, "warn", "已关闭");
  }
  if (autoIntervalValEl) autoIntervalValEl.textContent = lastAutoRefresh ? `${lastAutoRefresh.intervalSeconds || 600} 秒` : "—";
  if (autoLastSuccessValEl) autoLastSuccessValEl.textContent = (lastAutoRefresh && (lastAutoRefresh.lastSuccessAt || lastAutoRefresh.last_success_at)) ? formatSessionTime(lastAutoRefresh.lastSuccessAt || lastAutoRefresh.last_success_at) : "暂无";
  if (autoWorkerValEl) autoWorkerValEl.textContent = (lastAutoRefresh && lastAutoRefresh.workerRunning !== undefined) ? (lastAutoRefresh.workerRunning ? "运行中" : "未运行") : "—";

  if (!automationTaskListEl) return;

  const combined = [];
  serverTasks.forEach((t) => {
    const meta = taskStatusMeta(t.status);
    const detailParts = [];
    if (t.task_id) detailParts.push(t.task_id);
    if (t.attempts) detailParts.push(`尝试 ${t.attempts} 次`);
    if (t.error_code) detailParts.push(t.error_code);
    if (t.error_message) detailParts.push(t.error_message);
    combined.push({
      title: taskTypeLabel(t.task_type),
      statusKind: meta.kind,
      statusLabel: meta.label,
      detail: detailParts.join(" · "),
      at: t.finished_at || t.updated_at || t.created_at
    });
  });

  if (!combined.length && taskEvents.length) {
    taskEvents.forEach((t) => combined.push(t));
  }

  if (!combined.length) {
    automationTaskListEl.className = "empty-state";
    automationTaskListEl.innerHTML = tasksLoadedOnce
      ? "暂无后台任务记录。手动创建、批量操作或刷新 Session 后会显示在此处。"
      : "正在加载后台任务记录…";
    return;
  }

  automationTaskListEl.className = "timeline-list";
  automationTaskListEl.innerHTML = combined.map((t) => `
    <div class="timeline-item">
      <span class="timeline-dot ${normalizeStatusKind(t.statusKind, "info")}"></span>
      <div>
        <strong>${escapeHtml(t.title)}</strong>
        <span class="status-badge ${normalizeStatusKind(t.statusKind, "info")}" style="margin-left:6px;">${escapeHtml(t.statusLabel)}</span>
        ${t.detail ? `<div class="muted" style="font-size:12px;margin-top:2px;">${escapeHtml(t.detail)}</div>` : ""}
      </div>
      <span class="activity-time">${escapeHtml(formatSessionTime(t.at))}</span>
    </div>`).join("");
}

function renderTimeline() {
  if (!sessionTimelineEl) return;
  if (!timelineEvents.length) {
    sessionTimelineEl.innerHTML = '<div class="empty-state" style="padding:24px;">暂无事件记录。</div>';
    return;
  }
  sessionTimelineEl.innerHTML = timelineEvents.map((ev) => `
    <div class="timeline-item">
      <span class="timeline-dot ${normalizeStatusKind(ev.kind, "info")}"></span>
      <div>
        <strong>${escapeHtml(ev.title)}</strong>
        ${ev.detail ? `<div class="muted" style="font-size:12px;margin-top:2px;">${escapeHtml(ev.detail)}</div>` : ""}
      </div>
      <span class="activity-time">${ev.at.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}</span>
    </div>`).join("");
}

// ---------- Aliases ----------
function filterAliases(aliases) {
  const keyword = (aliasSearchDebounced || (aliasFilterInput ? aliasFilterInput.value : "") || "").trim().toLowerCase();
  const statusMode = aliasStatusFilter ? aliasStatusFilter.value : "all";
  const sortMode = aliasSortSelect ? aliasSortSelect.value : "newest";

  let result = aliases.filter((alias) => {
    if (statusMode === "active" && !alias.isActive) return false;
    if (statusMode === "inactive" && alias.isActive) return false;
    if (!keyword) return true;
    return [alias.hme, alias.anonymousId, alias.label, alias.note, alias.forwardToEmail, alias.isActive ? "active 启用" : "inactive 停用"]
      .some((value) => String(value || "").toLowerCase().includes(keyword));
  });

  result = result.slice();
  if (sortMode === "oldest") {
    result.sort((a, b) => Number(a.createTimestamp || 0) - Number(b.createTimestamp || 0));
  } else if (sortMode === "hme") {
    result.sort((a, b) => String(a.hme || "").localeCompare(String(b.hme || "")));
  } else if (sortMode === "label") {
    result.sort((a, b) => String(a.label || "").localeCompare(String(b.label || "")));
  } else {
    result.sort((a, b) => Number(b.createTimestamp || 0) - Number(a.createTimestamp || 0));
  }
  return result;
}

function updateAliasClearButton() {
  if (!aliasClearFiltersBtn) return;
  const hasFilter = Boolean((aliasFilterInput && aliasFilterInput.value.trim()) || (aliasStatusFilter && aliasStatusFilter.value !== "all") || (aliasSortSelect && aliasSortSelect.value !== "newest"));
  aliasClearFiltersBtn.hidden = !hasFilter;
}

function updateBatchBar() {
  const count = aliasSelectedIds.size;
  if (aliasBatchBar) aliasBatchBar.hidden = count === 0;
  if (aliasBatchCount) aliasBatchCount.textContent = `已选择 ${count} 项`;
  if (aliasStatSelectedPill) aliasStatSelectedPill.hidden = count === 0;
  if (aliasStatSelected) aliasStatSelected.textContent = String(count);
}

function setAliasRows(rows) {
  aliasRows = extractAliasRows(rows);
  lastAliasError = null;
  aliasesLoadedOnce = true;
  lastAliasSyncAt = new Date();
  const validIds = new Set(aliasRows.map((a) => a.anonymousId).filter(Boolean));
  for (const id of Array.from(aliasSelectedIds)) {
    if (!validIds.has(id)) aliasSelectedIds.delete(id);
  }
  renderAliases();
  renderSessionInfo();
  renderAutomationView();
  if (inboxLoadedOnce) renderMailAliasOptions();
  if (pathParamRow && !pathParamRow.hidden) renderPathParamPicker();
}

function renderAliasesSkeleton() {
  if (!tableEl) return;
  tableEl.innerHTML = Array.from({ length: 6 }, () => '<div class="skeleton skeleton-row"></div>').join("");
}

function renderAliases() {
  if (!tableEl || !aliasSourceEl) return;
  aliasSourceEl.textContent = JSON.stringify(aliasRows || [], null, 2);
  if (aliasCountSub) aliasCountSub.textContent = `${aliasRows.length} 条`;
  const activeCount = aliasRows.filter((a) => a.isActive).length;
  if (aliasStatTotal) aliasStatTotal.textContent = String(aliasRows.length);
  if (aliasStatActive) aliasStatActive.textContent = String(activeCount);
  if (aliasStatInactive) aliasStatInactive.textContent = String(aliasRows.length - activeCount);
  if (aliasLastSyncLabel) {
    aliasLastSyncLabel.textContent = lastAliasSyncAt ? `最近同步：${lastAliasSyncAt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}` : "";
  }
  updateAliasClearButton();
  updateBatchBar();

  if (aliasesLoading && !aliasesLoadedOnce) {
    renderAliasesSkeleton();
    return;
  }

  const filtered = filterAliases(aliasRows);
  if (!filtered.length) {
    if (!aliasesLoadedOnce) {
      renderAliasesSkeleton();
      return;
    }
    if (aliasRows.length) {
      tableEl.innerHTML = `
        <div class="empty-state">
          <div>没有符合当前筛选条件的隐私邮箱。</div>
          <div class="empty-state-actions">
            <button type="button" id="emptyClearFilterBtn">清除筛选条件</button>
          </div>
        </div>`;
      const btn = $("emptyClearFilterBtn");
      if (btn) btn.addEventListener("click", clearAliasFilters);
    } else {
      const sessionStatus = lastSessionStatus || {};
      const sessionError = lastAliasError || sessionStatus.lastErrorCode || sessionStatus.lastError || "";
      const sessionInfo = safeErrorInfo(sessionError);
      const sessionExpired = sessionInfo.code === "session_expired"
        || Boolean(sessionStatus.needsReauth || sessionStatus.refreshRejected);
      const emptyTitle = sessionExpired
        ? "Session 已失效，暂时无法加载隐私邮箱。"
        : sessionInfo.code === "session_invalid" && !sessionStatus.persistedSession
          ? "尚未导入 Session，暂时无法加载隐私邮箱。"
          : "当前没有隐私邮箱数据。";
      const emptyAction = sessionExpired
        ? "请前往「主账号与 Session」重新导入 Web Session。"
        : sessionInfo.code === "session_invalid" && !sessionStatus.persistedSession
          ? "请先导入 Copy as cURL 或 HAR。"
          : "确认 Session 可用后，可以重新同步隐私邮箱。";
      tableEl.innerHTML = `
        <div class="empty-state">
          <div>${escapeHtml(emptyTitle)}</div>
          <small>${escapeHtml(emptyAction)}</small>
          <div class="empty-state-actions">
            <button type="button" data-jump-view="session">前往导入 Session</button>
            <button type="button" class="primary" id="emptyCreateBtn">手动创建邮箱</button>
          </div>
        </div>`;
      const btn = $("emptyCreateBtn");
      if (btn) btn.addEventListener("click", openCreateDrawer);
    }
    return;
  }

  const allSelected = filtered.length > 0 && filtered.every((a) => a.anonymousId && aliasSelectedIds.has(a.anonymousId));
  const rows = filtered.map((alias, index) => {
    const active = alias.isActive;
    const toggleAction = active ? "disable" : "enable";
    const toggleLabel = active ? "停用" : "启用";
    const created = alias.createTimestamp ? new Date(Number(alias.createTimestamp)).toLocaleString() : (alias.createdAt ? formatSessionTime(alias.createdAt) : "—");
    const checked = alias.anonymousId && aliasSelectedIds.has(alias.anonymousId);
    const badgeHtml = active
      ? `<span class="status-badge ok">${ICONS.ok}<span>启用</span></span>`
      : `<span class="status-badge muted"><span>停用</span></span>`;
    return `<tr class="${checked ? "selected" : ""}">
      <td class="col-check">
        <input type="checkbox" data-action="select-alias" data-index="${index}" ${checked ? "checked" : ""} aria-label="选择 ${escapeHtml(alias.hme || "")}">
      </td>
      <td class="mono">
        <div class="hme-cell">
          <button type="button" class="copy-btn" data-action="copy-alias" data-index="${index}" title="复制邮箱地址" aria-label="复制邮箱地址">${ICONS.copy}</button>
          <span class="hme-addr" title="${escapeHtml(alias.hme || "")}">${escapeHtml(alias.hme || "")}</span>
        </div>
      </td>
      <td>${escapeHtml(alias.label || "—")}</td>
      <td class="note-cell" title="${escapeHtml(alias.note || "")}">${escapeHtml(alias.note || "—")}</td>
      <td class="mono">${escapeHtml(alias.forwardToEmail || "—")}</td>
      <td class="created-cell">${escapeHtml(created)}</td>
      <td>${badgeHtml}</td>
      <td class="row-actions">
        <button type="button" data-action="inbox-alias" data-index="${index}" title="查看此邮箱的收件">收件</button>
        <button type="button" data-action="toggle-alias" data-index="${index}" data-alias-action="${toggleAction}">${toggleLabel}</button>
        <button type="button" class="danger" data-action="delete-alias" data-index="${index}">删除</button>
      </td>
    </tr>`;
  }).join("");

  tableEl.innerHTML = `<table>
    <thead><tr>
      <th class="col-check"><input type="checkbox" id="aliasSelectAll" ${allSelected ? "checked" : ""} aria-label="全选当前列表"></th>
      <th>隐私邮箱地址</th><th>标签</th><th>备注</th><th>转发主账号</th><th>创建时间</th><th>状态</th><th>操作</th>
    </tr></thead>
    <tbody>${rows}</tbody>
  </table>`;

  const selectAll = $("aliasSelectAll");
  if (selectAll) {
    selectAll.addEventListener("change", () => {
      filtered.forEach((a) => {
        if (!a.anonymousId) return;
        if (selectAll.checked) aliasSelectedIds.add(a.anonymousId);
        else aliasSelectedIds.delete(a.anonymousId);
      });
      renderAliases();
    });
  }
}

function clearAliasFilters() {
  if (aliasFilterInput) aliasFilterInput.value = "";
  aliasSearchDebounced = "";
  if (aliasStatusFilter) aliasStatusFilter.value = "all";
  if (aliasSortSelect) aliasSortSelect.value = "newest";
  renderAliases();
}

let aliasFetchInFlight = null;
async function refreshAliasTable(forceSync = false) {
  if (aliasFetchInFlight) return aliasFetchInFlight;
  aliasFetchInFlight = fetchAliasesOnce(forceSync);
  try { return await aliasFetchInFlight; } finally { aliasFetchInFlight = null; }
}

async function fetchAliasesOnce(forceSync = false) {
  aliasesLoading = true;
  if (!aliasesLoadedOnce) renderAliasesSkeleton();
  try {
    const collected = [];
    let cursor = null;
    let firstPayload = null;
    for (let page = 0; page < 10; page += 1) {
      const params = new URLSearchParams({ limit: "100" });
      if (forceSync && page === 0) params.set("sync", "true");
      if (cursor) params.set("cursor", cursor);
      const response = await fetch(`/v1/aliases?${params.toString()}`, { headers: apiHeaders() });
      if (response.status === 401) { showModal(); return null; }
      const data = await response.json();
      if (data && data.meta) syncServerTime(data.meta);
      if (!response.ok || data.ok === false || !data.data) {
        lastAliasError = data && data.error ? data.error : "列表更新失败";
        if (aliasErrorBanner) {
          aliasErrorBanner.hidden = false;
          aliasErrorBannerText.textContent = data && data.error
            ? `列表更新失败：${safeErrorText(data.error)}`
            : "列表更新失败：已保留上一次成功数据";
        }
        return data;
      }
      if (!firstPayload) firstPayload = data;
      const rows = extractAliasRows(data.data);
      collected.push(...rows);
      const nextCursor = data.meta && data.meta.next_cursor;
      if (!nextCursor || Array.isArray(data.data)) break;
      cursor = nextCursor;
    }
    if (aliasErrorBanner) aliasErrorBanner.hidden = true;
    setAliasRows(collected);
    if (forceSync) toast(`已从 iCloud 同步 ${collected.length} 条隐私邮箱`, "ok");
    return firstPayload;
  } catch (error) {
    lastAliasError = error;
    if (aliasErrorBanner) {
      aliasErrorBanner.hidden = false;
      aliasErrorBannerText.textContent = "网络连接异常，已保留上一次成功数据。";
    }
    setStatus("列表刷新失败");
    return null;
  } finally {
    aliasesLoading = false;
    if (!aliasesLoadedOnce) { aliasesLoadedOnce = true; renderAliases(); }
  }
}

async function runAliasAction(alias, action) {
  showActualOutput({ running: true, action, anonymousId: alias.anonymousId });
  const data = await request(`/v1/aliases/${encodeURIComponent(alias.anonymousId || "")}/${action}`, {
    method: "POST",
    headers: apiHeaders()
  });
  await refreshAliasTable(false);
  return data;
}

async function runBatchAliasAction(action) {
  const targets = aliasRows.filter((a) => a.anonymousId && aliasSelectedIds.has(a.anonymousId));
  if (!targets.length) return;
  if (action === "copy") {
    await copyText(targets.map((a) => a.hme).filter(Boolean).join("\n"), `已复制 ${targets.length} 个地址`);
    return;
  }
  const verb = action === "delete" ? "删除" : action === "disable" ? "停用" : "启用";
  const confirmed = await openConfirm({
    title: `批量${verb}隐私邮箱`,
    message: `确定要${verb}已选择的 ${targets.length} 个隐私邮箱吗？${action === "delete" ? "此操作不可恢复。" : ""}`,
    detail: targets.slice(0, 6).map((a) => a.hme || a.anonymousId).join("\n") + (targets.length > 6 ? `\n…等共 ${targets.length} 项` : ""),
    okLabel: `确认${verb}`,
    danger: action === "delete"
  });
  if (!confirmed) return;

  const ids = targets.map((a) => a.anonymousId);
  const data = await request("/v1/aliases/batch", {
    method: "POST",
    headers: apiHeaders(),
    body: JSON.stringify({ ids, action })
  });
  aliasSelectedIds.clear();
  await refreshAliasTable(false);
  await loadTasks();

  if (data && data.data) {
    const succeeded = Number(data.data.succeeded ?? (Array.isArray(data.data.results) ? data.data.results.length : 0));
    const failedList = Array.isArray(data.data.failed) ? data.data.failed : [];
    const failedCount = Number(data.data.failedCount ?? failedList.length);
    if (!failedCount) {
      toast(`批量${verb}完成：成功 ${succeeded} 项`, "ok");
      recordTask(`批量${verb} ${targets.length} 个邮箱`, "ok", "完成", `全部成功 (${succeeded})`);
    } else {
      toast(`批量${verb}部分完成：成功 ${succeeded} / 失败 ${failedCount}`, "warn");
      recordTask(`批量${verb} ${targets.length} 个邮箱`, "warn", "部分失败", `成功 ${succeeded} / 失败 ${failedCount}`);
    }
  }
}

// ---------- Manual Create Right Drawer (3-step wizard) ----------
function generateIdemKey() {
  return `hme_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

function updateCreateStepUI() {
  if (!createStepper) return;
  createStepper.querySelectorAll(".step-item").forEach((el) => {
    const n = Number(el.dataset.step);
    el.classList.toggle("active", n === createStep);
    el.classList.toggle("done", n < createStep);
  });
  createStep1.hidden = createStep !== 1;
  createStep2.hidden = createStep !== 2;
  createStep3.hidden = createStep !== 3;
  createPrevBtn.hidden = createStep === 1;
  createNextBtn.hidden = createStep === 3;
  createConfirmBtn.hidden = createStep !== 3;

  const s = lastSessionStatus || {};
  $("createAccountMail").textContent = inferForwardTo(s);
  $("createAccountRegion").textContent = regionLabel(s);
  $("createAccountStatus").textContent = s.sessionValid ? "可用" : s.needsReauth ? "需重新导入" : "尚未确认";
  $("previewAccount").textContent = inferForwardTo(s);
  $("previewLabel").textContent = ($("createLabel").value || "").trim() || "—";
  $("previewNote").textContent = ($("createNote").value || "").trim() || "（无）";
  $("previewIdemKey").textContent = createIdemKey;
}

function openCreateDrawer() {
  createStep = 1;
  createIdemKey = generateIdemKey();
  createLastAddress = "";
  createErrorBox.hidden = true;
  createSuccessBox.hidden = true;
  createDrawerFoot.hidden = false;
  createAliasForm.querySelectorAll(".create-step").forEach((el) => el.hidden = true);
  updateCreateStepUI();
  createDrawerOverlay.classList.remove("hidden");
}

function closeCreateDrawer() {
  if (createDrawerOverlay) createDrawerOverlay.classList.add("hidden");
}

async function submitCreateAlias(event) {
  if (event) event.preventDefault();
  if (createSubmitting) return;
  const label = ($("createLabel").value || "").trim();
  if (!label) {
    createStep = 2;
    updateCreateStepUI();
    createErrorBox.hidden = false;
    createErrorText.textContent = "标签（label）为必填项。";
    $("createLabel").focus();
    return;
  }
  const note = $("createNote").value || "";
  createSubmitting = true;
  createErrorBox.hidden = true;
  createConfirmBtn.disabled = true;
  createConfirmBtn.textContent = "创建中…";
  try {
    const data = await request("/v1/aliases", {
      method: "POST",
      headers: apiHeaders(),
      body: JSON.stringify({ label, note, idempotency_key: createIdemKey })
    });
    if (data && data.data) {
      createLastAddress = data.data.hme || label;
      createResultAddr.textContent = createLastAddress;
      createStep1.hidden = true;
      createStep2.hidden = true;
      createStep3.hidden = true;
      createDrawerFoot.hidden = true;
      createSuccessBox.hidden = false;
      toast(`已创建 ${createLastAddress}`, "ok");
      recordEvent("ok", "创建隐私邮箱", `${createLastAddress} (${label})`);
      recordTask("手动创建隐私邮箱", "ok", "成功", createLastAddress);
      await refreshAliasTable(false);
      await loadTasks();
    } else {
      createErrorBox.hidden = false;
      createErrorText.textContent = "创建失败，请确认 Session 状态后重试（表单已保留）。";
      recordTask("手动创建隐私邮箱", "bad", "失败", label);
    }
  } finally {
    createSubmitting = false;
    createConfirmBtn.disabled = false;
    createConfirmBtn.textContent = "确认创建";
  }
}

async function exportAliasesCsv() {
  try {
    const response = await fetch("/v1/aliases/export.csv", { headers: apiHeaders() });
    if (response.status === 401) { showModal(); return; }
    const data = await response.json();
    if (!response.ok || data.ok === false || typeof data.data !== "string") {
      show(data, true);
      return;
    }
    const blob = new Blob(["\ufeff" + data.data], { type: "text/csv;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `hme-aliases-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(link.href);
    toast("CSV 已导出", "ok");
  } catch (error) {
    toast(`导出失败：${safeErrorText(error)}`, "bad");
  }
}

// ---------- Inbox ----------
function formatMailTime(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  const now = new Date();
  const sameDay = date.toDateString() === now.toDateString();
  return sameDay
    ? date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : date.toLocaleDateString([], { month: "numeric", day: "numeric" }) + " " + date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function extractVerificationCode(message) {
  const haystacks = [message.subject || "", message.snippet || "", message.textBody || "", (message.htmlBody || "").replace(/<[^>]+>/g, " ")];
  const labelled = /(?:code|verification|one[- ]?time|otp|pin|验证码|驗證碼|校验码|校驗碼|动态密码|動態密碼)\D{0,20}?(\d{4,8})/i;
  for (const text of haystacks) {
    const match = text.match(labelled);
    if (match) return match[1];
  }
  for (const text of haystacks) {
    const match = text.match(/(?:^|\s)(\d{6})(?:\s|$|[.,!])/);
    if (match) return match[1];
  }
  return null;
}

function renderMailFolders() {
  if (!mailFolderSelect) return;
  if (!mailFolders.length) {
    mailFolderSelect.innerHTML = '<option value="">未找到文件夹</option>';
    if (mailFolderRail) mailFolderRail.innerHTML = '<div class="muted" style="font-size:12px;padding:6px;">未找到文件夹</div>';
    return;
  }
  mailFolderSelect.innerHTML = mailFolders.map((folder) => {
    const unreadCount = Number(folder.unreadCount);
    const unread = Number.isSafeInteger(unreadCount) && unreadCount > 0 ? `（${unreadCount} 未读）` : "";
    return `<option value="${escapeHtml(folder.guid)}">${escapeHtml(folder.name)}${unread}</option>`;
  }).join("");
  const inbox = mailFolders.find((folder) => String(folder.role || "").toUpperCase() === "INBOX")
    || mailFolders.find((folder) => /inbox|收件/i.test(folder.name || ""))
    || mailFolders[0];
  mailFolderSelect.value = inbox.guid;
  renderMailFolderRail(inbox.guid);
}

function renderMailFolderRail(activeGuid) {
  if (!mailFolderRail) return;
  mailFolderRail.innerHTML = mailFolders.map((folder) => {
    const active = folder.guid === activeGuid;
    const unreadCount = Number(folder.unreadCount);
    const unread = Number.isSafeInteger(unreadCount) && unreadCount > 0
      ? `<span class="folder-count">${unreadCount}</span>`
      : "";
    return `<button type="button" class="folder-btn${active ? " active" : ""}" data-folder-guid="${escapeHtml(folder.guid)}">
      <span>${escapeHtml(folder.name)}</span>
      ${unread}
    </button>`;
  }).join("");
}

function renderMailAliasOptions() {
  if (!mailAliasSelect) return;
  const options = ['<option value="">全部邮件</option>'];
  aliasRows.forEach((alias) => {
    if (!alias.hme) return;
    const label = alias.label ? `${alias.label} — ${alias.hme}` : alias.hme;
    options.push(`<option value="${escapeHtml(alias.hme)}">${escapeHtml(label)}</option>`);
  });
  mailAliasSelect.innerHTML = options.join("");
  mailAliasSelect.value = mailAliasFilter;
  if (mailAliasSelect.value !== mailAliasFilter) {
    mailAliasSelect.insertAdjacentHTML("beforeend", `<option value="${escapeHtml(mailAliasFilter)}">${escapeHtml(mailAliasFilter)}</option>`);
    mailAliasSelect.value = mailAliasFilter;
  }
}

function mailLoadMoreHtml() {
  if (!mailTotal || mailAllMessages.length >= mailTotal) return "";
  return `<button type="button" class="load-more" data-action="load-more-mail">加载更早的邮件（已缓存 ${mailAllMessages.length}/${mailTotal}）</button>`;
}

function mailErrorNoticeHtml() {
  if (!mailLastError) return "";
  const info = safeErrorInfo(mailLastError);
  return `<div class="mail-inline-error" role="status">
    <span>邮件刷新失败：${escapeHtml(info.label)}。${escapeHtml(info.action)}</span>
    <button type="button" class="sm" data-action="retry-mail">重试</button>
  </div>`;
}

function renderMailList() {
  if (!mailListEl) return;
  const notice = mailErrorNoticeHtml();
  if (!mailMessages.length) {
    const empty = (mailAliasFilter || mailSearchKeyword || mailOnlyUnread)
      ? `<div class="empty-state"><div>没有符合筛选条件的邮件（已缓存 ${mailAllMessages.length} 封）。</div></div>`
      : '<div class="empty-state">此文件夹暂无邮件。</div>';
    mailListEl.innerHTML = notice + empty + mailLoadMoreHtml();
    return;
  }
  mailListEl.innerHTML = notice + mailMessages.map((message, index) => {
    const codeHint = extractVerificationCode(message);
    return `
      <button type="button" class="mail-item${message.guid === currentMailGuid ? " active" : ""}${message.isRead === false ? " unread" : ""}" data-mail-index="${index}">
        <span class="mail-item-top"><span class="mail-from">${escapeHtml(message.from || "(未知发件人)")}</span><span class="mail-date">${escapeHtml(formatMailTime(message.date))}</span></span>
        <span class="mail-subject">${escapeHtml(message.subject || "(无主题)")}</span>
        ${message.snippet ? `<span class="mail-snippet">${escapeHtml(message.snippet)}</span>` : ""}
        <span class="mail-tags">
          ${codeHint ? `<span class="mail-tag code">含验证码</span>` : ""}
          ${message.to ? `<span class="mail-tag">${escapeHtml(message.to)}</span>` : ""}
        </span>
      </button>`;
  }).join("") + mailLoadMoreHtml();
}

function normalizedMailAddresses(value) {
  const text = String(value || "").trim().toLowerCase();
  if (!text) return [];
  const found = text.match(/[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+/gi) || [];
  return Array.from(new Set([text, ...found.map((item) => item.toLowerCase())]));
}

function mailAddressMatches(value, expected) {
  const target = String(expected || "").trim().toLowerCase();
  if (!target) return true;
  return normalizedMailAddresses(value).some((item) => item === target || item.includes(target) || target.includes(item));
}

function applyMailFilter() {
  const aliasKey = (mailAliasFilter || "").trim().toLowerCase();
  const searchKey = (mailSearchKeyword || "").trim().toLowerCase();
  mailMessages = mailAllMessages.filter((message) => {
    if (aliasKey && !mailAddressMatches(message.to, aliasKey)) return false;
    if (mailOnlyUnread && message.isRead !== false) return false;
    if (searchKey) {
      const hay = [message.from, message.subject, message.snippet, message.to].map((v) => String(v || "").toLowerCase()).join(" ");
      if (!hay.includes(searchKey)) return false;
    }
    return true;
  });
  renderMailList();
  renderOverview();
  const at = mailCacheAt ? mailCacheAt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "";
  setStatus(aliasKey || searchKey || mailOnlyUnread
    ? `显示 ${mailMessages.length} 封（缓存 ${mailAllMessages.length} 封 · ${at}）`
    : `已缓存 ${mailAllMessages.length} 封（${at}）`);
}

function sanitizeMailHtml(html) {
  const parser = new DOMParser();
  const parsed = parser.parseFromString(String(html ?? ""), "text/html");

  const normalizeAttributeValue = (value) => {
    let normalized = String(value ?? "");
    for (let index = 0; index < 3; index += 1) {
      try {
        const decoded = decodeURIComponent(normalized);
        if (decoded === normalized) break;
        normalized = decoded;
      } catch (_) {
        break;
      }
    }
    return normalized.replace(/[\u0000-\u001f\u007f\u0080-\u009f\s]+/g, "").toLowerCase();
  };

  parsed
    .querySelectorAll("script, iframe, object, embed, base, link, meta, form, style, svg, math, template")
    .forEach((node) => node.remove());

  parsed.querySelectorAll("*").forEach((node) => {
    Array.from(node.attributes).forEach((attribute) => {
      const name = attribute.name.toLowerCase();
      const value = attribute.value.trim();

      if (
        name.startsWith("on") ||
        ["src", "srcset", "action", "formaction", "background", "ping", "srcdoc", "target", "download"].includes(name)
      ) {
        node.removeAttribute(attribute.name);
        return;
      }

      if (["href", "xlink:href"].includes(name)) {
        const normalized = normalizeAttributeValue(value);
        if (normalized && !normalized.startsWith("#")) {
          node.removeAttribute(attribute.name);
        }
        return;
      }

      if (name === "style") {
        node.removeAttribute(attribute.name);
        return;
      }
    });
  });

  return parsed.body.innerHTML;
}

function renderMailReader(message) {
  if (!mailReaderEl) return;
  if (!message) {
    if (inboxGrid) inboxGrid.classList.remove("reading");
    mailReaderEl.innerHTML = '<div class="empty-state">从左侧选择一封邮件即可阅读内容；检测到验证码时可一键复制。</div>';
    return;
  }
  if (inboxGrid) inboxGrid.classList.add("reading");
  const code = extractVerificationCode(message);
  const attachments = Array.isArray(message.attachments) && message.attachments.length
    ? `<div class="mail-attachments">附件：${message.attachments.map((a) => escapeHtml(a.filename || a.name || "(未命名)")).join("、")}</div>`
    : "";
  let bodyHtml;
  if (message.htmlBody) {
    bodyHtml = `<iframe class="mail-html" sandbox="" referrerpolicy="no-referrer" title="邮件内容"></iframe>`;
  } else if (message.textBody) {
    bodyHtml = `<pre class="mail-text">${escapeHtml(message.textBody)}</pre>`;
  } else {
    bodyHtml = '<div class="empty-state">（此邮件没有可显示的正文内容）</div>';
  }
  mailReaderEl.innerHTML = `
    <div class="mail-reader-toolbar">
      <button type="button" class="sm mail-back-btn" id="mailBackBtn">← 返回列表</button>
      ${message.to ? `<button type="button" class="sm" id="mailCopyToBtn">复制收件地址</button>` : ""}
      <button type="button" class="sm ghost" id="mailReloadBtn">重新加载</button>
    </div>
    <div class="mail-head">
      <div class="mail-head-subject">${escapeHtml(message.subject || "(无主题)")}</div>
      <dl class="mail-meta">
        <dt>发件人</dt><dd>${escapeHtml(message.from || "未知")}</dd>
        <dt>收件人</dt><dd class="mono">${escapeHtml(message.to || "未知")}</dd>
        <dt>时间</dt><dd>${escapeHtml(message.date ? new Date(message.date).toLocaleString() : "未知")}</dd>
      </dl>
      ${code ? `<button type="button" class="code-chip" data-code="${escapeHtml(code)}" title="点击复制验证码">验证码 <strong>${escapeHtml(code)}</strong>（点击复制）</button>` : ""}
      ${attachments}
    </div>
    ${bodyHtml}`;
  const frame = mailReaderEl.querySelector("iframe.mail-html");
  if (frame && message.htmlBody) frame.srcdoc = sanitizeMailHtml(message.htmlBody);
  const chip = mailReaderEl.querySelector(".code-chip");
  if (chip) chip.addEventListener("click", () => copyText(chip.dataset.code, "已复制验证码"));
  const backBtn = $("mailBackBtn");
  if (backBtn) backBtn.addEventListener("click", () => { if (inboxGrid) inboxGrid.classList.remove("reading"); });
  const copyToBtn = $("mailCopyToBtn");
  if (copyToBtn) copyToBtn.addEventListener("click", () => copyText(message.to, "已复制邮箱"));
  const reloadBtn = $("mailReloadBtn");
  if (reloadBtn) reloadBtn.addEventListener("click", () => {
    mailDetailCache.delete(message.guid);
    const idx = mailMessages.findIndex((m) => m.guid === message.guid);
    if (idx >= 0) openMailMessage(idx);
  });
}

async function loadMailFolders() {
  try {
    const response = await fetch("/v1/mail/folders", { headers: apiHeaders() });
    if (response.status === 401) { showModal(); return false; }
    const data = await response.json();
    if (!response.ok || data.ok === false || !Array.isArray(data.data)) {
      mailLastError = data && data.error ? data.error : "加载文件夹失败";
      renderMailError(data);
      renderSessionInfo();
      return false;
    }
    mailLastError = null;
    mailFolders = data.data;
    renderMailFolders();
    renderSessionInfo();
    return true;
  } catch (error) {
    mailLastError = { code: safeErrorInfo(error).code };
    renderMailError({ error: mailLastError });
    renderSessionInfo();
    return false;
  }
}

async function loadMailMessages(force = false) {
  const folder = mailFolderSelect ? mailFolderSelect.value : "";
  if (!folder) return;
  renderMailFolderRail(folder);
  if (!force && folder === mailCacheFolder && mailAllMessages.length) {
    applyMailFilter();
    return;
  }
  const sameFolder = folder === mailCacheFolder;
  if (mailFetchController) mailFetchController.abort();
  mailFetchController = new AbortController();
  const seq = ++mailReqSeq;
  mailListEl.innerHTML = Array.from({ length: 5 }, () => '<div class="skeleton skeleton-block"></div>').join("");
  try {
    const response = await fetch(`/v1/mail/messages?folder=${encodeURIComponent(folder)}&limit=100`, {
      headers: apiHeaders(),
      signal: mailFetchController.signal
    });
    if (seq !== mailReqSeq) return;
    if (response.status === 401) { showModal(); return; }
    const data = await response.json();
    if (!response.ok || data.ok === false || !data.data) {
      mailLastError = data && data.error ? data.error : "加载失败";
      renderMailError(data);
      renderSessionInfo();
      return;
    }
    mailLastError = null;
    mailAllMessages = Array.isArray(data.data.messages) ? data.data.messages : [];
    mailCacheFolder = folder;
    mailCacheAt = new Date();
    const total = Number(data.data.total);
    mailTotal = Number.isFinite(total) ? total : null;
    if (!sameFolder || !mailAllMessages.some((message) => message.guid === currentMailGuid)) {
      currentMailGuid = null;
      renderMailReader(null);
    }
    applyMailFilter();
    renderSessionInfo();
  } catch (error) {
    if (error && error.name === "AbortError") return;
    mailLastError = { code: safeErrorInfo(error).code };
    renderMailError({ error: mailLastError });
    renderSessionInfo();
  }
}

async function loadMoreMailMessages(button) {
  if (!mailCacheFolder) return;
  if (button) { button.disabled = true; button.textContent = "加载中…"; }
  try {
    const offset = mailAllMessages.length;
    const response = await fetch(`/v1/mail/messages?folder=${encodeURIComponent(mailCacheFolder)}&limit=100&offset=${offset}`, { headers: apiHeaders() });
    if (response.status === 401) { showModal(); return; }
    const data = await response.json();
    if (!response.ok || data.ok === false || !data.data) {
      mailLastError = data && data.error ? data.error : "加载更多邮件失败";
      renderMailError(data);
      renderSessionInfo();
      return;
    }
    const known = new Set(mailAllMessages.map((message) => message.guid));
    const fresh = (Array.isArray(data.data.messages) ? data.data.messages : []).filter((message) => !known.has(message.guid));
    mailAllMessages = mailAllMessages.concat(fresh);
    const total = Number(data.data.total);
    if (Number.isFinite(total)) mailTotal = total;
    if (!fresh.length) mailTotal = mailAllMessages.length;
    applyMailFilter();
  } catch (error) {
    mailLastError = { code: safeErrorInfo(error).code };
    toast(safeErrorText(error, "加载更多失败："), "bad");
    renderMailError({ error: mailLastError });
    renderSessionInfo();
  }
}

async function openMailMessage(index) {
  const summary = mailMessages[index];
  if (!summary || !summary.guid) return;
  currentMailGuid = summary.guid;
  renderMailList();
  const cached = mailDetailCache.get(summary.guid);
  if (cached) { renderMailReader({ ...summary, ...cached }); return; }
  if (inboxGrid) inboxGrid.classList.add("reading");
  mailReaderEl.innerHTML = Array.from({ length: 4 }, () => '<div class="skeleton skeleton-row"></div>').join("");
  if (mailDetailController) mailDetailController.abort();
  mailDetailController = new AbortController();
  try {
    const response = await fetch(`/v1/mail/messages/${encodeURIComponent(summary.guid)}`, {
      headers: apiHeaders(),
      signal: mailDetailController.signal
    });
    if (response.status === 401) { showModal(); return; }
    const data = await response.json();
    if (!response.ok || data.ok === false || !data.data) {
      renderMailReader({ ...summary, textBody: "", htmlBody: "" });
      toast(safeErrorText(data && data.error ? data.error : data, "读取邮件失败："), "warn");
      return;
    }
    mailDetailCache.set(summary.guid, data.data);
    renderMailReader({ ...summary, ...data.data });
  } catch (error) {
    if (error && error.name === "AbortError") return;
    toast(safeErrorText(error, "读取邮件失败："), "bad");
  }
}

function renderMailError(data) {
  const info = safeErrorInfo(data && data.error ? data.error : data);
  if (mailAllMessages.length) {
    renderMailList();
    return;
  }
  mailListEl.innerHTML = `
    <div class="empty-state">
      <div>${escapeHtml(info.label)}</div>
      <small>${escapeHtml(info.action)}</small>
      <div class="empty-state-actions">
        <button type="button" class="sm primary" data-jump-view="session">前往导入 Session</button>
      </div>
    </div>`;
}

async function initInbox() {
  if (!mailFolderSelect) return false;
  if (inboxInitPromise) return inboxInitPromise;
  inboxLoading = true;
  inboxInitPromise = (async () => {
    if (!aliasRows.length) await refreshAliasTable(false);
    renderMailAliasOptions();
    const loaded = await loadMailFolders();
    if (!loaded) return false;
    await loadMailMessages();
    inboxLoadedOnce = true;
    return true;
  })().finally(() => {
    inboxLoading = false;
    inboxInitPromise = null;
  });
  return inboxInitPromise;
}

async function openInboxForAlias(hme) {
  mailAliasFilter = String(hme || "");
  if (inboxLoadedOnce) {
    renderMailAliasOptions();
    showView("inbox", { preserveMailAliasFilter: true });
    await loadMailMessages();
  } else {
    showView("inbox", { preserveMailAliasFilter: true });
    await initInbox();
  }
}

function resetMailCache() {
  mailAllMessages = [];
  mailMessages = [];
  mailCacheFolder = null;
  mailCacheAt = null;
  mailTotal = null;
  mailLastError = null;
  mailDetailCache.clear();
  currentMailGuid = null;
}

// ---------- Inbox Polling ----------
function startMailPolling() {
  if (mailPollTimer !== null) return;
  mailPollTimer = window.setInterval(pollMailOnce, MAIL_POLL_MS);
}
function stopMailPolling() {
  if (mailPollTimer !== null) {
    window.clearInterval(mailPollTimer);
    mailPollTimer = null;
  }
}
async function pollMailOnce() {
  if (!mailCacheFolder || document.hidden) return;
  try {
    const response = await fetch(`/v1/mail/messages?folder=${encodeURIComponent(mailCacheFolder)}&limit=100`, { headers: apiHeaders() });
    if (response.status === 401) { stopMailPolling(); showModal(); return; }
    const data = await response.json();
    if (!response.ok || data.ok === false || !data.data) {
      mailLastError = data && data.error ? data.error : "邮件轮询失败";
      renderMailError(data);
      renderSessionInfo();
      return;
    }
    mailLastError = null;
    const known = new Set(mailAllMessages.map((message) => message.guid));
    const fresh = (Array.isArray(data.data.messages) ? data.data.messages : []).filter((message) => !known.has(message.guid));
    const total = Number(data.data.total);
    if (Number.isFinite(total)) mailTotal = total;
    mailCacheAt = new Date();
    if (fresh.length) {
      mailAllMessages = fresh.concat(mailAllMessages);
      applyMailFilter();
      toast(`收到 ${fresh.length} 封新邮件`, "ok");
      recordEvent("info", `收到 ${fresh.length} 封新邮件`, fresh[0].subject || "");
    }
    renderSessionInfo();
  } catch (error) {
    if (error && error.name === "AbortError") return;
    mailLastError = { code: safeErrorInfo(error).code };
    renderMailError({ error: mailLastError });
    renderSessionInfo();
  }
}
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) pollMailOnce();
});

// ---------- Session Actions ----------
async function loadStatus() {
  try {
    const response = await fetch("/v1/session/status", { headers: apiHeaders() });
    if (response.status === 401) { showModal(); return; }
    const data = await response.json();
    if (data && data.meta) syncServerTime(data.meta);
    if (data && data.data) renderSessionInfo(data.data);
  } catch (error) { /* keep prior status */ }
}

async function refreshSessionAfterImport() {
  const data = await request("/v1/session/refresh", { method: "POST", headers: apiHeaders() });
  if (data && data.data) {
    lastSessionRefreshAt = data.data.lastRefreshAt || new Date();
    renderSessionInfo(data.data);
    if (data.data.needsReauth) {
      recordEvent("bad", "导入后校验失败", safeErrorText(data.data.lastError || "session_expired"));
      toast("Session 需要重新导入", "bad");
      return;
    }
    if (data.data.sessionValid) {
      recordEvent("ok", "导入并校验成功", "Session 可用");
      toast("Session 已刷新，列表已同步", "ok");
    }
  }
}

async function submitImportSession() {
  const curlText = ($("importCurl").value || "").trim();
  const resultEl = $("importResult");
  resultEl.hidden = false;
  if (!curlText) { resultEl.textContent = "请先粘贴 list?clientBuildNumber 请求的 Copy as cURL (bash) 或 HAR JSON。"; return; }
  resultEl.textContent = "导入中…";
  let data = null;
  try {
    const response = await fetch("/v1/session/import", {
      method: "POST",
      headers: apiHeaders(),
      body: JSON.stringify({ curl_text: curlText })
    });
    if (response.status === 401) {
      showModal();
      resultEl.textContent = "API Key 无效或已退出登录，请重新解锁后再导入。";
      return;
    }
    data = await response.json();
    if (!response.ok || data.ok === false) {
      show(data, true);
      const info = classifyError(data.error || data);
      resultEl.textContent = `导入失败（${info.label}）\n建议：${info.action}`;
      recordEvent("bad", "Session 导入失败", info.label);
      return;
    }
    show(data);
  } catch (error) {
    resultEl.textContent = safeErrorText(error, "导入请求失败：");
    toast("导入请求失败，请确认服务器仍在运行", "bad");
    return;
  }
  resultEl.textContent = JSON.stringify(data.data, null, 2);
  $("importCurl").value = "";
  const importedRegion = data.data && data.data.region === "china" ? "中国大陆（icloud.com.cn）" : "全球（icloud.com）";
  toast(`Session 已导入（${importedRegion}），正在刷新与同步…`, "ok");
  recordEvent("ok", "已导入新 Session", importedRegion);
  recordTask("导入 Web Session", "ok", "成功", importedRegion);
  resetMailCache();
  await refreshSessionAfterImport();
  await loadStatus();
  await refreshAliasTable(true);
  void initInbox();
}

// ---------- API Builder ----------
function setSelectedOperation(operationName) {
  currentOperation = operations[operationName] ? operationName : "list";
  endpointList.querySelectorAll("[data-endpoint]").forEach((button) => {
    const isActive = button.dataset.endpoint === currentOperation;
    button.classList.toggle("active", isActive);
    button.setAttribute("aria-pressed", isActive ? "true" : "false");
  });
  syncRequestPreview();
  showResponseExample();
  renderPathParamPicker();
}

function templateParam(operationName = currentOperation) {
  const path = (operations[operationName] || {}).path || "";
  if (path.includes("{anonymousId}")) return "anonymousId";
  if (path.includes("{guid}")) return "guid";
  if (path.includes("{taskId}")) return "taskId";
  return null;
}

async function renderPathParamPicker() {
  if (!pathParamRow) return;
  const param = templateParam();
  if (!param) { pathParamRow.hidden = true; return; }
  pathParamRow.hidden = false;
  if (param === "anonymousId" && !aliasRows.length && !aliasesLoadedOnce) await refreshAliasTable(false);
  if (param === "taskId" && !serverTasks.length && !tasksLoadedOnce) await loadTasks();
  const options = ['<option value="">选择后自动填入 path…</option>'];
  if (param === "anonymousId") {
    aliasRows.forEach((alias) => {
      if (!alias.anonymousId) return;
      const label = `${alias.label || alias.hme || alias.anonymousId} — ${alias.hme || alias.anonymousId}`;
      options.push(`<option value="${escapeHtml(alias.anonymousId)}">${escapeHtml(label)}</option>`);
    });
    if (options.length === 1) options.push('<option value="" disabled>（暂无邮箱数据，请先到「隐私邮箱」刷新）</option>');
  } else if (param === "taskId") {
    serverTasks.forEach((task) => {
      if (!task.task_id) return;
      const label = `${taskTypeLabel(task.task_type)} (${task.status}) — ${task.task_id}`;
      options.push(`<option value="${escapeHtml(task.task_id)}">${escapeHtml(label)}</option>`);
    });
    if (options.length === 1) options.push('<option value="" disabled>（暂无任务数据，请先到「任务与保活」刷新）</option>');
  } else {
    mailAllMessages.forEach((message) => {
      if (!message.guid) return;
      const label = `${message.subject || "(无主题)"} — ${message.guid}`;
      options.push(`<option value="${escapeHtml(message.guid)}">${escapeHtml(label)}</option>`);
    });
    if (options.length === 1) options.push('<option value="" disabled>（请先到「邮件」加载邮件）</option>');
  }
  pathParamSelect.innerHTML = options.join("");
  if (pathParamText) {
    pathParamText.textContent = param === "anonymousId"
      ? "选择邮箱（自动填入 anonymousId）"
      : param === "taskId"
        ? "选择任务（自动填入 taskId）"
        : "选择邮件（自动填入 guid）";
  }
}

function requestTemplate(operationName = currentOperation) {
  const operation = operations[operationName] || operations.list;
  const headers = operation.noAuth
    ? {}
    : { "X-API-Key": readApiKey() || API_KEY_PLACEHOLDER, ...(operation.body ? { "Content-Type": "application/json" } : {}) };
  return {
    method: operation.method,
    path: operation.path,
    headers,
    body: operation.body
  };
}
function syncRequestPreview() {
  const requestData = requestTemplate();
  methodBadge.textContent = requestData.method;
  requestPreviewEl.value = JSON.stringify(requestData, null, 2);
  responsePreviewEl.textContent = JSON.stringify(responseExamples[currentOperation] || responseExamples.list, null, 2);
  syncCurlFromRequestEditor();
}
function showCurl(method, path, body, headers = {}) {
  const op = operations[currentOperation] || {};
  const origin = window.location.origin && window.location.origin.startsWith("http") ? window.location.origin : "http://127.0.0.1:8000";
  const key = headers["X-API-Key"] || headers["x-api-key"] || readApiKey() || API_KEY_PLACEHOLDER;
  const authPart = op.noAuth && !headers["X-API-Key"] ? "" : ` \\\n  -H "X-API-Key: ${key}"`;
  const bodyPart = body ? ` \\\n  -H "Content-Type: application/json" \\\n  --data '${JSON.stringify(body)}'` : "";
  curlOutputEl.textContent = `curl -X ${method} "${origin}${path}"${authPart}${bodyPart}`;
}
function readRequestJson(validate = false) {
  try {
    const data = JSON.parse(requestPreviewEl.value || "{}");
    if (validate && (!data.method || !data.path)) throw new Error("method and path are required");
    if (validate && (/\{anonymousId\}|\{guid\}|\{taskId\}/.test(String(data.path)))) {
      show({ ok: false, data: null, error: { code: "MISSING_PATH_PARAM", message: "请先把 path 中的占位符替换为真实 ID。" }, meta: META }, true);
      throw new Error("MISSING_PATH_PARAM");
    }
    return data;
  } catch (error) {
    if (validate && String(error.message || error) === "MISSING_PATH_PARAM") throw error;
    if (validate) {
      show({ ok: false, data: null, error: { code: "INVALID_REQUEST_JSON", message: "API 请求 JSON 格式错误" }, meta: META }, true);
      throw error;
    }
    return null;
  }
}
function syncCurlFromRequestEditor() {
  const requestData = readRequestJson(false);
  if (!requestData) { curlOutputEl.textContent = "API 请求 JSON 格式错误，修正后将自动同步 cURL。"; return; }
  methodBadge.textContent = requestData.method || "GET";
  showCurl(requestData.method || "GET", requestData.path || "/v1/aliases", requestData.body, requestData.headers || {});
}
async function runSelectedOperation(operationName = null) {
  if (operationName) setSelectedOperation(operationName);
  else syncCurlFromRequestEditor();
  const requestData = readRequestJson(true);
  const activeOperation = operationName || currentOperation;
  const path = String(requestData.path || "");
  if (path.includes("/delete")) {
    const ok = await openConfirm({
      title: "删除隐私邮箱",
      message: `确定要删除 ${path} 指定的隐私邮箱？此操作不可恢复。`,
      okLabel: "确认删除",
      danger: true
    });
    if (!ok) return null;
  }
  const op = operations[activeOperation] || {};
  const headers = { ...(requestData.headers || {}) };
  if (!op.noAuth && !headers["X-API-Key"] && !headers["x-api-key"]) headers["X-API-Key"] = readApiKey();
  if (requestData.body != null && !headers["Content-Type"] && !headers["content-type"]) headers["Content-Type"] = "application/json";
  const data = await request(requestData.path, {
    method: requestData.method,
    headers,
    body: requestData.body != null ? JSON.stringify(requestData.body) : undefined
  });
  if (data && data.data && activeOperation === "list") setAliasRows(data.data);
  if (data && data.data && activeOperation === "refresh") {
    lastSessionRefreshAt = data.data.lastRefreshAt || new Date();
    renderSessionInfo(data.data);
    if (data.data.needsReauth) {
      recordEvent("bad", "Session 刷新失败", "需要重新导入");
      toast("Session 需要重新导入", "bad");
      return data;
    }
    if (data.data.sessionValid) {
      recordEvent("ok", "Session 刷新成功", "列表已同步");
      await refreshAliasTable(false);
      toast("Session 已刷新，列表已同步", "ok");
    }
  }
  if (data && data.data && ["create", "batch", "disable", "enable", "delete"].includes(activeOperation)) await refreshAliasTable(false);
  return data;
}

// ---------- API Key Modal ----------
function showModal() {
  apiKeyModal.classList.remove("hidden");
  modalError.style.display = "none";
  modalApiKeyInput.value = "";
  modalApiKeyInput.focus();
}
function hideModal() { apiKeyModal.classList.add("hidden"); }
async function verifyApiKey(key) {
  try {
    const res = await fetch("/v1/session/status", { headers: { "X-API-Key": key } });
    return res.status === 401 ? "unauthorized" : "ok";
  } catch { return "network"; }
}
function showModalError(message) {
  modalError.style.display = "block";
  modalError.textContent = message;
}
async function handleModalSubmit() {
  const key = modalApiKeyInput.value.trim();
  if (!key) { showModalError("请输入 API Key"); return; }
  const result = await verifyApiKey(key);
  if (result === "ok") { setStoredApiKey(key); hideModal(); init(); }
  else if (result === "network") showModalError("无法连接到服务器，请确认服务仍在运行后重试。");
  else showModalError("API Key 无效");
}

// ---------- Theme Toggle ----------
const themeToggle = $("themeToggle");
function effectiveTheme() {
  const set = document.documentElement.dataset.theme;
  if (set === "light" || set === "dark") return set;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}
function updateThemeIcon() {
  const dark = effectiveTheme() === "dark";
  themeToggle.querySelector(".ico-sun").hidden = !dark;
  themeToggle.querySelector(".ico-moon").hidden = dark;
}
function toggleTheme() {
  const next = effectiveTheme() === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem(THEME_KEY, next); } catch (e) {}
  updateThemeIcon();
}

// ---------- Global Event Wiring ----------
document.addEventListener("click", (event) => {
  const jump = event.target.closest("[data-jump-view]");
  if (jump) { showView(jump.dataset.jumpView); }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    if (!confirmModal.classList.contains("hidden")) closeConfirm(false);
    else if (!createDrawerOverlay.classList.contains("hidden")) closeCreateDrawer();
    else closeMobileSidebar();
  }
});

document.querySelectorAll("[data-view]").forEach((el) => el.addEventListener("click", () => showView(el.dataset.view)));
if (mobileMenuBtn) mobileMenuBtn.addEventListener("click", toggleMobileSidebar);
if (sidebarBackdrop) sidebarBackdrop.addEventListener("click", closeMobileSidebar);
$("logoutBtn").addEventListener("click", () => { localStorage.removeItem(STORAGE_KEY); showModal(); });
themeToggle.addEventListener("click", toggleTheme);
updateThemeIcon();

// Confirm modal
confirmOkBtn.addEventListener("click", () => closeConfirm(true));
confirmCancelBtn.addEventListener("click", () => closeConfirm(false));

// Overview
const overviewRefreshBtn = $("overviewRefreshBtn");
if (overviewRefreshBtn) overviewRefreshBtn.addEventListener("click", async () => {
  await Promise.all([loadStatus(), loadAutoRefresh(), refreshAliasTable(false), loadTasks()]);
  toast("总览状态已更新", "ok");
});

// Aliases toolbar (debounced 300ms search)
aliasFilterInput.addEventListener("input", () => {
  if (aliasFilterTimer) window.clearTimeout(aliasFilterTimer);
  aliasFilterTimer = window.setTimeout(() => {
    aliasSearchDebounced = aliasFilterInput.value || "";
    renderAliases();
  }, 300);
});
aliasStatusFilter.addEventListener("change", renderAliases);
aliasSortSelect.addEventListener("change", renderAliases);
aliasClearFiltersBtn.addEventListener("click", clearAliasFilters);
$("refreshListBtn").addEventListener("click", () => refreshAliasTable(true));
$("aliasRetryBtn").addEventListener("click", () => refreshAliasTable(false));
$("exportCsvBtn").addEventListener("click", exportAliasesCsv);

// Batch actions
$("batchCopyBtn").addEventListener("click", () => runBatchAliasAction("copy"));
$("batchEnableBtn").addEventListener("click", () => runBatchAliasAction("enable"));
$("batchDisableBtn").addEventListener("click", () => runBatchAliasAction("disable"));
$("batchDeleteBtn").addEventListener("click", () => runBatchAliasAction("delete"));
$("batchClearBtn").addEventListener("click", () => { aliasSelectedIds.clear(); renderAliases(); });

// Create drawer
$("createAliasBtn").addEventListener("click", openCreateDrawer);
$("createDrawerCloseBtn").addEventListener("click", closeCreateDrawer);
$("createDrawerCancelBtn").addEventListener("click", closeCreateDrawer);
$("createCancelBtn").addEventListener("click", closeCreateDrawer);
createDrawerOverlay.addEventListener("click", (e) => { if (e.target === createDrawerOverlay) closeCreateDrawer(); });
createPrevBtn.addEventListener("click", () => { if (createStep > 1) { createStep--; createErrorBox.hidden = true; updateCreateStepUI(); } });
createNextBtn.addEventListener("click", () => {
  if (createStep === 2 && !($("createLabel").value || "").trim()) {
    createErrorBox.hidden = false;
    createErrorText.textContent = "请输入标签（label）后再继续。";
    $("createLabel").focus();
    return;
  }
  createErrorBox.hidden = true;
  if (createStep < 3) { createStep++; updateCreateStepUI(); }
});
createConfirmBtn.addEventListener("click", submitCreateAlias);
createAliasForm.addEventListener("submit", submitCreateAlias);
$("createCopyAddrBtn").addEventListener("click", () => copyText(createLastAddress, "已复制新邮箱"));
$("createOpenInboxBtn").addEventListener("click", () => { closeCreateDrawer(); openInboxForAlias(createLastAddress); });
$("createAnotherBtn").addEventListener("click", () => {
  $("createLabel").value = "";
  $("createNote").value = "";
  openCreateDrawer();
});

// Alias tabs & table row actions
aliasTabs.addEventListener("click", (event) => {
  const button = event.target.closest("[data-alias-tab]");
  if (!button) return;
  const source = button.dataset.aliasTab === "source";
  aliasTabs.querySelectorAll("[data-alias-tab]").forEach((b) => {
    const on = b === button;
    b.classList.toggle("active", on);
    b.setAttribute("aria-selected", on ? "true" : "false");
  });
  tableEl.hidden = source;
  aliasSourceEl.hidden = !source;
});
tableEl.addEventListener("click", async (event) => {
  const selectBox = event.target.closest('[data-action="select-alias"]');
  if (selectBox) {
    const alias = filterAliases(aliasRows)[Number(selectBox.dataset.index)];
    if (alias && alias.anonymousId) {
      if (selectBox.checked) aliasSelectedIds.add(alias.anonymousId);
      else aliasSelectedIds.delete(alias.anonymousId);
      renderAliases();
    }
    return;
  }
  const copyButton = event.target.closest('[data-action="copy-alias"]');
  const inboxButton = event.target.closest('[data-action="inbox-alias"]');
  const toggleButton = event.target.closest('[data-action="toggle-alias"]');
  const deleteButton = event.target.closest('[data-action="delete-alias"]');
  const button = copyButton || inboxButton || toggleButton || deleteButton;
  if (!button) return;
  const alias = filterAliases(aliasRows)[Number(button.dataset.index)];
  if (!alias) return;
  if (copyButton) { await copyText(alias.hme || "", "已复制邮箱"); return; }
  if (inboxButton) { await openInboxForAlias(alias.hme || ""); return; }
  if (!alias.anonymousId) return;
  if (toggleButton) {
    const action = toggleButton.dataset.aliasAction || "disable";
    const data = await runAliasAction(alias, action);
    if (data && data.ok !== false) {
      toast(`${action === "disable" ? "已停用" : "已启用"} ${alias.hme || alias.anonymousId}`, "ok");
      recordTask(`${action === "disable" ? "停用" : "启用"}邮箱`, "ok", "成功", alias.hme || alias.anonymousId);
    }
    return;
  }
  const ok = await openConfirm({
    title: "删除隐私邮箱",
    message: "确定要停用并删除以下隐私邮箱？此操作不可恢复。",
    detail: alias.hme || alias.anonymousId,
    okLabel: "确认删除",
    danger: true
  });
  if (!ok) return;
  if (alias.isActive) await runAliasAction(alias, "disable");
  const data = await runAliasAction(alias, "delete");
  if (data && data.ok !== false) {
    toast(`已删除 ${alias.hme || alias.anonymousId}`, "ok");
    recordTask("删除隐私邮箱", "ok", "成功", alias.hme || alias.anonymousId);
  }
});

// Mail inbox events
$("refreshMailBtn").addEventListener("click", async () => { await loadMailFolders(); await loadMailMessages(true); });
mailFolderSelect.addEventListener("change", () => loadMailMessages());
if (mailFolderRail) mailFolderRail.addEventListener("click", (event) => {
  const btn = event.target.closest("[data-folder-guid]");
  if (!btn) return;
  mailFolderSelect.value = btn.dataset.folderGuid;
  loadMailMessages();
});
mailAliasSelect.addEventListener("change", () => {
  mailAliasFilter = mailAliasSelect.value || "";
  if (mailCacheFolder && mailAllMessages.length) applyMailFilter();
  else loadMailMessages();
});
if (mailSearchInput) mailSearchInput.addEventListener("input", () => {
  mailSearchKeyword = mailSearchInput.value || "";
  applyMailFilter();
});
if (mailUnreadOnly) mailUnreadOnly.addEventListener("change", () => {
  mailOnlyUnread = mailUnreadOnly.checked;
  applyMailFilter();
});
mailListEl.addEventListener("click", (event) => {
  const moreButton = event.target.closest('[data-action="load-more-mail"]');
  if (moreButton) { loadMoreMailMessages(moreButton); return; }
  const retryButton = event.target.closest('[data-action="retry-mail"]');
  if (retryButton) {
    void (async () => {
      const loaded = await loadMailFolders();
      if (loaded) await loadMailMessages(true);
    })();
    return;
  }
  const item = event.target.closest("[data-mail-index]");
  if (item) openMailMessage(Number(item.dataset.mailIndex));
});

// Builder events
endpointList.addEventListener("click", (event) => {
  const button = event.target.closest("[data-endpoint]");
  if (button) setSelectedOperation(button.dataset.endpoint);
});
pathParamSelect.addEventListener("change", () => {
  const value = pathParamSelect.value;
  const param = templateParam();
  if (!value || !param) return;
  const template = (operations[currentOperation] || {}).path || "";
  const requestData = readRequestJson(false) || requestTemplate();
  requestData.path = template.replace(`{${param}}`, encodeURIComponent(value));
  requestPreviewEl.value = JSON.stringify(requestData, null, 2);
  syncCurlFromRequestEditor();
  toast(`已填入 ${param}`, "ok");
});
requestPreviewEl.addEventListener("input", syncCurlFromRequestEditor);
$("sendBtn").addEventListener("click", () => runSelectedOperation());
const copyCurlBtn = $("copyCurlBtn");
if (copyCurlBtn) copyCurlBtn.addEventListener("click", () => copyText(curlOutputEl.textContent || "", "已复制 cURL"));

// Session & Automation events
$("checkSessionBtn").addEventListener("click", async () => { await loadStatus(); toast("已更新 Session 状态", "ok"); });
$("refreshSessionBtn").addEventListener("click", () => runSelectedOperation("refresh"));
$("saveAutoRefreshBtn").addEventListener("click", saveAutoRefreshSettings);
$("runAutoRefreshBtn").addEventListener("click", runAutoRefreshNow);
$("autoPageRunBtn").addEventListener("click", runAutoRefreshNow);
const refreshTasksBtn = $("refreshTasksBtn");
if (refreshTasksBtn) refreshTasksBtn.addEventListener("click", async () => { await loadTasks(); toast("任务列表已刷新", "ok"); });
if (taskStatusFilter) taskStatusFilter.addEventListener("change", loadTasks);
$("importSubmitBtn").addEventListener("click", submitImportSession);
$("importClearBtn").addEventListener("click", () => {
  $("importCurl").value = "";
  $("importResult").hidden = true;
});

// Modal submit
modalApiKeyInput.addEventListener("keydown", (event) => { if (event.key === "Enter") handleModalSubmit(); });
$("modalSubmitBtn").addEventListener("click", handleModalSubmit);

// ---------- Init ----------
function init() {
  setSelectedOperation("list");
  const initialView = (window.location.hash || "").replace("#", "");
  showView(VIEW_TITLES[initialView] ? initialView : "aliases");
  loadAutoRefresh();
  loadStatus();
  loadTasks();
  startMailPolling();
}

(async () => {
  const stored = getStoredApiKey();
  const result = stored ? await verifyApiKey(stored) : "unauthorized";
  if (result === "ok") { hideModal(); init(); }
  else {
    showModal();
    if (result === "network") showModalError("无法连接到服务器，请确认服务仍在运行后重试。");
  }
})();
