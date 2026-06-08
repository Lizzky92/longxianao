/**
 * app.js — LEBO CLAW / 龙虾脑 手机前端
 *
 * Phase 1:
 * - 动态连接 WebSocket (禁止写死 localhost)
 * - POST /api/task 创建任务
 * - 实时展示 step_update / task_complete / agent_status
 */

(function () {
  "use strict";

  // ── DOM 引用 ────────────────────────────────────────────────
  const taskInput = document.getElementById("taskInput");
  const sendBtn = document.getElementById("sendBtn");
  const agentStatusEl = document.getElementById("agentStatus");
  const agentStatusText = document.getElementById("agentStatusText");
  const timeline = document.getElementById("timeline");
  const emptyState = document.getElementById("emptyState");
  const infoBox = document.getElementById("infoBox");

  // ── 状态 ────────────────────────────────────────────────────
  let ws = null;
  let isAgentOnline = false;
  let currentTaskId = null;

  // ── 工具函数 ────────────────────────────────────────────────

  function formatTime(ts) {
    // ts 可能是毫秒时间戳
    const d = ts ? new Date(ts) : new Date();
    const h = String(d.getHours()).padStart(2, "0");
    const m = String(d.getMinutes()).padStart(2, "0");
    const s = String(d.getSeconds()).padStart(2, "0");
    return `${h}:${m}:${s}`;
  }

  function showInfo(message, type) {
    infoBox.style.display = "block";
    infoBox.className = "info-box " + (type || "info");
    infoBox.textContent = message;
  }

  function hideInfo() {
    infoBox.style.display = "none";
  }

  function addTimelineEvent(status, message, taskStatus) {
    // 隐藏空状态
    emptyState.style.display = "none";
    timeline.style.display = "block";

    const event = document.createElement("div");
    event.className = "event";

    if (taskStatus === "TASK_COMPLETED" || taskStatus === "success") {
      event.classList.add("completed");
    } else if (
      taskStatus === "TASK_FAILED" ||
      taskStatus === "failed" ||
      taskStatus === "CANCELLED"
    ) {
      event.classList.add("failed");
    } else {
      event.classList.add("active");
    }

    const timeEl = document.createElement("div");
    timeEl.className = "time";
    timeEl.textContent = formatTime(Date.now());

    const tag = document.createElement("span");
    tag.className = "status-tag";
    if (taskStatus === "TASK_COMPLETED" || taskStatus === "success") {
      tag.classList.add("completed");
      tag.textContent = "已完成";
    } else if (taskStatus === "TASK_FAILED" || taskStatus === "failed") {
      tag.classList.add("failed");
      tag.textContent = "失败";
    } else if (taskStatus === "EXECUTING" || taskStatus === "done") {
      tag.classList.add("executing");
      tag.textContent = "执行中";
    } else {
      tag.classList.add("created");
      tag.textContent = "已创建";
    }

    const desc = document.createElement("div");
    desc.className = "desc";
    desc.textContent = message;

    event.appendChild(timeEl);
    event.appendChild(tag);
    event.appendChild(desc);
    timeline.appendChild(event);

    // 自动滚动到底部
    event.scrollIntoView({ behavior: "smooth", block: "end" });
  }

  function clearTimeline() {
    timeline.innerHTML = "";
    timeline.style.display = "none";
    emptyState.style.display = "flex";
    hideInfo();
  }

  // ── Agent 状态更新 ──────────────────────────────────────────

  function setAgentOnline(agentId) {
    isAgentOnline = true;
    agentStatusEl.className = "agent-status online";
    agentStatusText.textContent = agentId
      ? `Windows Agent 已连接: ${agentId}`
      : "Windows Agent 已连接";
    sendBtn.disabled = false;
  }

  function setAgentOffline() {
    isAgentOnline = false;
    agentStatusEl.className = "agent-status offline";
    agentStatusText.textContent = "Windows Agent 未连接";
    sendBtn.disabled = true;
  }

  // ── WebSocket 连接 ──────────────────────────────────────────

  function connectWebSocket() {
    // 必须使用 window.location 动态构造，禁止写死 localhost
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws/mobile`;

    console.log("正在连接 WebSocket:", wsUrl);

    ws = new WebSocket(wsUrl);

    ws.onopen = function () {
      console.log("WebSocket 已连接");
    };

    ws.onmessage = function (event) {
      try {
        const msg = JSON.parse(event.data);
        handleMessage(msg);
      } catch (e) {
        console.error("WebSocket 消息解析失败:", e);
      }
    };

    ws.onclose = function () {
      console.log("WebSocket 已断开，5 秒后重连...");
      // 不要立即设置为离线，等待重连
      setTimeout(function () {
        if (ws.readyState === WebSocket.CLOSED) {
          setAgentOffline();
          connectWebSocket();
        }
      }, 5000);
    };

    ws.onerror = function (err) {
      console.error("WebSocket 错误:", err);
    };
  }

  // ── 消息处理 ────────────────────────────────────────────────

  function handleMessage(msg) {
    const type = msg.type;

    switch (type) {
      case "agent_status":
        if (msg.status === "online") {
          setAgentOnline(msg.agent_id || "");
        } else {
          setAgentOffline();
        }
        break;

      case "step_update":
        addTimelineEvent("executing", msg.message || msg.step_name, "done");
        showInfo(msg.message || msg.step_name, "info");
        break;

      case "task_complete":
        if (msg.status === "success") {
          addTimelineEvent("completed", msg.message || "任务完成", "success");
          showInfo(msg.message || "任务已完成", "success");
        } else {
          addTimelineEvent("failed", msg.message || "任务失败", "failed");
          showInfo(msg.message || "任务失败", "error");
        }
        currentTaskId = null;
        sendBtn.disabled = false;
        break;

      case "task_failed":
        addTimelineEvent("failed", msg.message || "任务失败", "failed");
        showInfo(msg.message || "任务失败", "error");
        currentTaskId = null;
        sendBtn.disabled = false;
        break;

      default:
        console.log("收到未知消息类型:", type, msg);
    }
  }

  // ── 发送任务 ────────────────────────────────────────────────

  async function sendTask() {
    const text = taskInput.value.trim();
    if (!text) return;

    // 检查 Agent 状态
    if (!isAgentOnline) {
      showInfo("Windows Agent 未连接，请先启动 Agent", "error");
      return;
    }

    sendBtn.disabled = true;

    try {
      const resp = await fetch("/api/task", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_input: text }),
      });

      const result = await resp.json();

      if (resp.status === 503 || !result.ok) {
        showInfo(result.message || "Windows Agent 未连接，请先启动 Agent", "error");
        sendBtn.disabled = false;
        return;
      }

      // 成功：记录 task_id
      currentTaskId = result.task_id;
      taskInput.value = "";

      // 立即在时间线追加本地事件
      addTimelineEvent("created", `任务已创建，已下发给 Windows Agent`, "TASK_CREATED");

      showInfo("任务已创建，等待 Windows Agent 执行", "info");
    } catch (err) {
      console.error("发送任务失败:", err);
      showInfo("网络错误，请检查后端是否已启动", "error");
      sendBtn.disabled = false;
    }
  }

  // ── 初始化 ──────────────────────────────────────────────────

  function init() {
    // 设置初始状态为离线
    setAgentOffline();

    // 连接 WebSocket
    connectWebSocket();

    // 发送按钮事件
    sendBtn.addEventListener("click", sendTask);

    // 回车发送
    taskInput.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendTask();
      }
    });

    console.log("LEBO CLAW 前端已初始化");
  }

  // DOM 加载完成后初始化
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
