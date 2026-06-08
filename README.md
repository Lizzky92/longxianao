# LEBO CLAW / 龙虾脑

跨屏 AI 电脑助手 Demo。用户在手机网页端输入自然语言指令，系统驱动 Windows 电脑执行任务，并在手机端实时反馈执行状态。

---

## 架构

```
┌───────────────┐    WebSocket / HTTP    ┌──────────────────┐    WebSocket    ┌─────────────────┐
│   手机网页端    │ ◄──────────────────► │   云端 Backend    │ ◄──────────────► │  Windows Agent  │
│               │                       │  (FastAPI)       │                 │  (轻量执行器)    │
│ - 任务输入     │                       │ - Session Mgr    │                 │ - 注册/心跳     │
│ - 状态时间线   │                       │ - 消息路由       │                 │ - 接收指令      │
│ - Agent 状态   │                       │ - Agent 管理     │                 │ - Dummy_Skill   │
└───────────────┘                       └──────────────────┘                 └─────────────────┘
```

---

## 目录结构

```
lebo-claw/
├── backend/
│   ├── app.py              # FastAPI 主入口
│   ├── gateway.py           # WebSocket 网关 (Agent + Mobile)
│   └── session_manager.py   # 内存会话管理
├── agent/
│   ├── agent.py             # Agent 启动入口
│   ├── core.py              # Agent Core 状态机
│   └── websocket_client.py  # WebSocket 客户端 (连接/心跳/重连)
├── frontend/
│   ├── index.html           # 手机端页面
│   ├── app.js               # 前端逻辑
│   └── style.css            # 极简主义样式 (克兰因蓝)
├── requirements.txt
└── README.md
```

---

## 安装依赖

```bash
cd lebo-claw
pip install -r requirements.txt
```

---

## 启动

### 1. 启动后端

```bash
cd backend
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

### 2. 启动 Agent

另开一个终端：

```bash
cd agent
python agent.py --gateway ws://127.0.0.1:8000/ws/agent
```

### 3. 手机访问

在 Windows 电脑上执行 `ipconfig` 找到本机局域网 IP，在手机浏览器打开：

```
http://电脑局域网IP:8000
```

---

## Phase 1 验收步骤

| # | 步骤 | 预期 |
|---|------|------|
| 1 | 启动后端 | 控制台输出 "LEBO CLAW / 龙虾脑 后端已启动" |
| 2 | 打开前端 | 浏览器显示 "LEBO CLAW / 龙虾脑" 页面，Agent 状态为 "未连接" |
| 3 | 启动 Agent | 后端日志显示 Agent register 和 heartbeat |
| 4 | 前端状态更新 | 前端显示 "Windows Agent 已连接" |
| 5 | 输入任务并发送 | 前端显示 "任务已创建，已下发给 Windows Agent" |
| 6 | 执行 Dummy_Skill | Agent 依次回传 step_update，前端时间线逐步更新 |
| 7 | 任务完成 | Agent 回传 task_complete，前端显示 "模拟任务已完成" |
| 8 | Agent 断线重连 | 停止 Agent 后前端显示离线，重新启动后恢复在线 |

---

## 当前已实现能力 (Phase 1)

- ✅ FastAPI 后端 HTTP + WebSocket
- ✅ POST /api/task 创建任务
- ✅ Agent WebSocket 注册、心跳、断线重连 (指数退避)
- ✅ Mobile WebSocket 实时广播任务状态
- ✅ Agent 上线/离线广播 agent_status
- ✅ Dummy_Skill 模拟执行 (step_update + task_complete)
- ✅ 后端收到 step_update/task_complete 同步更新 session_manager 状态
- ✅ 手机前端实时时间线展示
- ✅ 前端 WebSocket 地址动态构建 (window.location)
- ✅ task_id UUID4 动态生成
- ✅ Agent asyncio.gather 并发运行心跳和消息接收

## 当前未实现能力

- ❌ 真实腾讯会议控制
- ❌ 真实浏览器控制 (Playwright)
- ❌ 桌面自动化 (UIAutomation / pywinauto)
- ❌ LLM 接入 / ReAct 编排
- ❌ 截图采集与展示
- ❌ 数据库持久化
- ❌ 多 Agent 支持
- ❌ 登录系统 / 多租户

## Phase 2 建议

1. 实现 `system_screenshot` 和截图缩略图上传
2. 实现 observation minimal / light / full 分级
3. 手机端展示 Windows 截图
4. 实现 `browser_open` / `browser_snapshot` 等 Browser Tools
5. 实现 `desktop_launch_app` / `desktop_snapshot` 等 Desktop Tools
6. 实现 Movie_Play_Skill 打通 B 站搜索播放
7. 实现 Meeting_Join_Skill 和 Meeting_Create_Quick_Skill
