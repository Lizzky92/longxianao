/**
 * app.js — LEBO CLAW / 龙虾脑 手机前端
 *
 * Phase 1:
 * - 动态连接 WebSocket (禁止写死 localhost)
 * - POST /api/task 创建任务
 * - 实时展示 step_update / task_complete / agent_status
 *
 * Phase 2:
 * - 展示 skill_name
 * - 展示执行步骤
 * - 展示 task_complete 详情 (status, final_observation, error.code)
 * - SystemStatusSkill 特殊文案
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

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }

  // ── 时间线 ──────────────────────────────────────────────────

  function addTimelineEvent(status, message, statusLabel, extra) {
    // 隐藏空状态
    emptyState.style.display = "none";
    timeline.style.display = "block";

    const event = document.createElement("div");
    event.className = "event";

    if (status === "completed" || status === "success") {
      event.classList.add("completed");
    } else if (status === "failed") {
      event.classList.add("failed");
    } else {
      event.classList.add("active");
    }

    const timeEl = document.createElement("div");
    timeEl.className = "time";
    timeEl.textContent = formatTime(Date.now());

    const tag = document.createElement("span");
    tag.className = "status-tag";
    if (status === "completed" || status === "success") {
      tag.classList.add("completed");
      tag.textContent = statusLabel || "已完成";
    } else if (status === "failed") {
      tag.classList.add("failed");
      tag.textContent = statusLabel || "失败";
    } else if (status === "done" || status === "executing") {
      tag.classList.add("executing");
      tag.textContent = statusLabel || "执行中";
    } else {
      tag.classList.add("created");
      tag.textContent = statusLabel || "已创建";
    }

    const desc = document.createElement("div");
    desc.className = "desc";

    // Build description content
    var descHtml = escapeHtml(message);

    // 如果有 extra 信息（skill_name 等），展示
    if (extra && extra.skillName) {
      descHtml =
        '<div class="skill-badge">' +
        escapeHtml(extra.skillName) +
        "</div> " +
        descHtml;
    }
    desc.innerHTML = descHtml;

    event.appendChild(timeEl);
    event.appendChild(tag);
    event.appendChild(desc);
    timeline.appendChild(event);

    // 自动滚动到底部
    event.scrollIntoView({ behavior: "smooth", block: "end" });
  }

  function addDetailBlock(data) {
    /* 添加详情块 — 用于展示 final_observation 或 error.code */
    if (!data) return;

    var html = "";

    // Phase 3: Browser summary inline
    if (data.browserSummary) {
      html +=
        '<div class="detail-block browser-info">' +
        data.browserSummary +
        "</div>";
    }

    if (data.searchVerified !== undefined) {
      var svText = data.searchVerified ? "✅ 搜索已触发" : "⚠️ 搜索状态待确认";
      html +=
        '<div class="detail-block ' +
        (data.searchVerified ? "search-ok" : "search-warning") +
        '">' +
        "<strong>搜索触发:</strong> " +
        svText +
        "</div>";
    }

    if (data.finalObservation) {
      html +=
        '<div class="detail-block"><strong>final_observation:</strong><pre>' +
        escapeHtml(
          JSON.stringify(data.finalObservation, null, 2)
        ) +
        "</pre></div>";
    }
    if (data.errorCode) {
      html +=
        '<div class="detail-block error-code">' +
        '<strong>error.code:</strong> ' +
        escapeHtml(data.errorCode) +
        "</div>";
    }

    if (!html) return;

    var lastEvent = timeline.lastElementChild;
    if (lastEvent) {
      var detailDiv = document.createElement("div");
      detailDiv.className = "event-detail";
      detailDiv.innerHTML = html;
      lastEvent.appendChild(detailDiv);
    }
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
        addTimelineEvent(
          "done",
          msg.message || msg.step_name,
          "执行中",
          { skillName: msg.skill_name }
        );
        showInfo(msg.message || msg.step_name, "info");
        break;

      case "task_complete": {
        var taskStatus = msg.status || "success";
        var isSuccess = taskStatus === "success";
        var statusLabel = isSuccess ? "任务完成" : "失败";
        var message = msg.message || (isSuccess ? "任务完成" : "任务失败");

        // 对 SystemStatusSkill 做特殊状态文案
        let finalObs = msg.final_observation;
        if (
          msg.skill_name === "SystemStatusSkill" &&
          finalObs &&
          finalObs.data &&
          finalObs.data.status_reason === "executing_current_skill"
        ) {
          message = "Agent 正在响应本次状态查询";
        }

        addTimelineEvent(
          isSuccess ? "completed" : "failed",
          message,
          statusLabel,
          { skillName: msg.skill_name }
        );

        // 展示 final_observation 和 error.code
        var detailData = {};
        if (finalObs) {
          detailData.finalObservation = finalObs;

          // Phase 3: Browser specific inline info
          if (finalObs.data && finalObs.data.refs_preview) {
            var refsPreview = finalObs.data.refs_preview;
            var refCount = finalObs.data.ref_count || refsPreview.length;
            var snapshotId = finalObs.data.snapshot_id || "";
            var pageUrl = finalObs.data.url || "";
            var pageTitle = finalObs.data.title || "";

            // Add summary line before the JSON
            var summaryHtml =
              '<div class="browser-summary">' +
              "<div><strong>URL:</strong> " + escapeHtml(pageUrl) + "</div>" +
              "<div><strong>标题:</strong> " + escapeHtml(pageTitle) + "</div>" +
              "<div><strong>快照:</strong> " + escapeHtml(snapshotId) +
              " | <strong>元素:</strong> " + refCount +
              " | <strong>refs:</strong> " + refsPreview.length + "</div>" +
              "</div>";

            // Add to detailData for rendering
            detailData.browserSummary = summaryHtml;
          }

          // Phase 3: search_verified info
          if (finalObs.data && finalObs.data.search_verified !== undefined) {
            var sv = finalObs.data.search_verified;
            detailData.searchVerified = sv;
          }
        }
        if (!isSuccess && finalObs && finalObs.error && finalObs.error.code) {
          detailData.errorCode = finalObs.error.code;
        }
        addDetailBlock(detailData);

        if (isSuccess) {
          showInfo(message, "success");
        } else {
          showInfo(message, "error");
        }

        currentTaskId = null;
        sendBtn.disabled = false;
        break;
      }

      case "task_failed":
        addTimelineEvent("failed", msg.message || "任务失败", "失败", {
          skillName: msg.skill_name,
        });
        // 如果有 final_observation 和 error，展示
        if (msg.final_observation) {
          var detail = { finalObservation: msg.final_observation };
          if (
            msg.final_observation.error &&
            msg.final_observation.error.code
          ) {
            detail.errorCode = msg.final_observation.error.code;
          }
          addDetailBlock(detail);
        }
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
      addTimelineEvent(
        "created",
        "任务已创建，已下发给 Windows Agent",
        "已创建"
      );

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

    console.log("LEBO CLAW 前端已初始化 (Phase 2)");
  }

  // DOM 加载完成后初始化
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
