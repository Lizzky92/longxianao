# LEBO CLAW / 龙虾脑

跨屏 AI 电脑助手 Demo。用户在手机网页端输入自然语言指令，系统驱动 Windows 电脑执行任务，并在手机端实时反馈执行状态。

---

## 架构

```
┌───────────────┐    WebSocket / HTTP    ┌──────────────────┐    WebSocket    ┌─────────────────────┐
│   手机网页端    │ ◄──────────────────► │   云端 Backend    │ ◄──────────────► │   Windows Agent     │
│               │                       │  (FastAPI)       │                 │  (轻量无状态执行器)  │
│ - 任务输入     │                       │ - Session Mgr    │                 │ - 注册/心跳/重连    │
│ - 状态时间线   │                       │ - 消息路由       │                 │ - Skill 执行       │
│ - Agent 状态   │                       │ - Skill 分发     │                 │ - Tool 调用        │
│ - 详情展示     │                       │ - Agent 管理     │                 │ - Event 回传       │
└───────────────┘                       └──────────────────┘                 └─────────────────────┘
```

---

## 目录结构

```
lebo-claw/
├── backend/
│   ├── app.py                  # FastAPI 主入口
│   ├── gateway.py              # WebSocket 网关 (Agent + Mobile)
│   ├── session_manager.py      # 内存会话管理
│   └── skill_dispatcher.py     # Phase 2: 规则分发 skill_call
├── agent/
│   ├── agent.py                # Agent 启动入口
│   ├── core.py                 # Agent Core 状态机
│   ├── websocket_client.py     # WebSocket 客户端 (连接/心跳/重连/路由)
│   ├── skill_registry.py       # Phase 2: Skill 注册表
│   ├── tools/                  # Phase 2: 基础工具层
│   │   ├── tool_result.py
│   │   ├── system_url.py       # system_open_url
│   │   ├── apps.py             # app_open
│   │   └── system_status.py    # system_status_snapshot
│   └── skills/                 # Phase 2: 确定性 Skill 层
│       ├── context.py          # SkillContext + EventReporter
│       ├── base.py             # BaseSkill 抽象基类
│       ├── dummy_skill.py      # Dummy_Skill (保留 Phase 1)
│       ├── open_url_skill.py   # OpenUrlSkill
│       ├── open_app_skill.py   # OpenAppSkill
│       ├── system_status_skill.py  # SystemStatusSkill
│       └── unsupported_target_skill.py  # UnsupportedTargetSkill
├── frontend/
│   ├── index.html              # 手机端页面
│   ├── app.js                  # 前端逻辑 (Phase 2 增强)
│   └── style.css               # 极简主义样式 (克兰因蓝)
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

## Phase 2 已实现能力

| 能力 | 说明 |
|------|------|
| ✅ 基础 Tool 层 | system_open_url / app_open / system_status_snapshot |
| ✅ 统一 ToolResult | 对齐 AGENTS.md 错误结构 |
| ✅ 基础 Skill 层 | 5 个确定性 Skill |
| ✅ SkillContext + EventReporter | Skill 通过 reporter 回传事件，不直接操作 WebSocket |
| ✅ EventReporter 耗时计算 | total_duration_ms 由 EventReporter 自动计算 |
| ✅ Skill Registry | 根据 skill_name 查找并执行 Skill |
| ✅ OpenUrlSkill | 使用系统默认浏览器安全打开 URL |
| ✅ OpenAppSkill | 基于白名单安全打开 Windows 应用 |
| ✅ SystemStatusSkill | 返回系统与 Agent 运行状态 |
| ✅ UnsupportedTargetSkill | 告知用户该能力属于后续阶段 |
| ✅ 后端规则分发 | skill_dispatcher 根据用户输入构造 skill_call |
| ✅ AGENT_BUSY 并发保护 | Agent 执行中拒绝新任务 |
| ✅ SKILL_NOT_FOUND 异常闭环 | 未知 Skill 回显 error.code |
| ✅ 后端状态机对齐 AGENTS.md | TASK_CREATED → DISPATCHING_TO_AGENT → RUNNING → COMPLETED / FAILED |
| ✅ 手机端展示增强 | skill_name、步骤、final_observation、error.code |
| ✅ 统一 observation 外壳 | level、screenshot_thumbnail、active_window_title、data、error、timestamp |

## 支持的手机端输入示例

```
打开百度                    → 系统默认浏览器打开百度
打开 baidu                  → 同上
打开必应                    → 系统默认浏览器打开必应
打开 bing                   → 同上
打开记事本                  → 系统发起打开记事本
打开计算器                  → 系统发起打开计算器
打开画图                    → 系统发起打开画图
查看电脑状态                → 返回基础系统信息
搜索一部热门电影并播放相关视频  → 告知该能力将在 Phase 3/4 实现
加入腾讯会议，会议码1234       → 告知该能力将在 Phase 5/6 实现
创建一个腾讯会议              → 告知该能力将在 Phase 5/6 实现
随便输入一句话               → 走 Dummy_Skill 模拟执行
```

---

## Phase 1 验收步骤 (仍可用)

| # | 步骤 | 预期 |
|---|------|------|
| 1 | 启动后端 | 控制台输出 "LEBO CLAW / 龙虾脑 后端已启动" |
| 2 | 打开前端 | 浏览器显示 "LEBO CLAW / 龙虾脑" 页面，Agent 状态为 "未连接" |
| 3 | 启动 Agent | 后端日志显示 Agent register 和 heartbeat |
| 4 | 前端状态更新 | 前端显示 "Windows Agent 已连接" |
| 5 | 随便输入一句话（不走百度/会议等关键词） | Dummy_Skill 模拟执行，逐步回传 step_update |
| 6 | 任务完成 | Agent 回传 task_complete，前端显示 "模拟任务已完成" |
| 7 | Agent 断线重连 | 停止 Agent 后前端显示离线，重新启动后恢复在线 |

---

## Phase 2 验收步骤

| # | 步骤 | 预期 |
|---|------|------|
| 1 | 输入"打开百度" | Windows 默认浏览器发起打开百度，前端展示 step_update + task_complete |
| 2 | 输入"打开记事本" | Windows 发起打开记事本，前端展示 skill_name 和完成状态 |
| 3 | 输入"打开计算器" | Windows 发起打开计算器 |
| 4 | 输入"打开画图" | Windows 发起打开画图 |
| 5 | 输入"查看电脑状态" | 前端展示系统状态 JSON |
| 6 | 输入"搜索一部热门电影并播放相关视频" | 前端告知该能力在 Phase 3/4 实现，展示 error.code = TARGET_NOT_SUPPORTED_IN_PHASE2 |
| 7 | 输入"加入腾讯会议，会议码1234" | 前端告知该能力在 Phase 5/6 实现，展示 error.code = TARGET_NOT_SUPPORTED_IN_PHASE2 |
| 8 | 输入"创建一个腾讯会议" | 前端告知该能力在 Phase 5/6 实现 |
| 9 | 连续快速创建两个任务 | 第二个任务返回 AGENT_BUSY |
| 10 | 所有结果通过 step_update / task_complete 回传 | 时间线逐步展示每一步 |
| 11 | final_observation 使用统一外壳 | 每个 task_complete 都包含 level / screenshot_thumbnail / active_window_title / data / error / timestamp |

---

## 当前未实现能力 (Phase 2 阶段)

```
Phase 2 尚未实现：
- 真实腾讯会议控制
- 真实浏览器 DOM 自动化
- Playwright 浏览器自动化
- pywinauto / UIAutomation 桌面自动化
- 截图采集与展示
- 截图识别
- 控件 ref_map 与 ref 定位
- LLM 任务规划与意图理解
- 多 Agent 调度
- 数据库持久化
- 登录系统 / 多租户
```

## Phase 3 建议

```
Phase 3 建议进入 Browser Tools 和 Movie_Play_Skill：
1. browser_open — 使用 Playwright 打开受控浏览器
2. browser_snapshot — 获取 Accessibility Tree / ref
3. browser_click_ref — 基于 ref 点击元素
4. browser_type_ref — 基于 ref 输入文本
5. browser_press_key — 键盘按键
6. browser_scroll — 页面滚动
7. verify_video_playing — 验证视频播放状态
8. Movie_Play_Skill — 组合 Browser Tools 完成 B 站搜索播放
```

## Phase 5 / Phase 6 建议

```
Phase 5 建议进入 Desktop Tools：
1. desktop_launch_app — 启动桌面应用
2. desktop_snapshot — UIA 控件树 + ref_map
3. desktop_click_ref / desktop_type_ref — 基于 ref 操作
4. desktop_print_control_identifiers — 调试工具

Phase 6 建议进入 Meeting Skills：
1. Meeting_Join_Skill — 输入会议码加入会议
2. Meeting_Create_Quick_Skill — 快速创建会议
3. 登录弹窗 / 权限弹窗的人工确认
```

---

## 协议示意

### Cloud → Agent: skill_call

```json
{
  "type": "skill_call",
  "task_id": "task-4f9a2c1b",
  "skill_name": "OpenUrlSkill",
  "params": {"url": "https://www.baidu.com"},
  "observation_level": "light",
  "timeout_ms": 60000
}
```

### Agent → Cloud: task_complete (success)

```json
{
  "type": "task_complete",
  "task_id": "task-4f9a2c1b",
  "skill_name": "OpenUrlSkill",
  "status": "success",
  "message": "网页打开任务已发起",
  "final_observation": {
    "level": "light",
    "screenshot_thumbnail": null,
    "active_window_title": null,
    "data": {"url": "https://www.baidu.com"},
    "error": null,
    "timestamp": 1717891234567
  },
  "total_steps": 1,
  "total_duration_ms": 800
}
```

### Agent → Cloud: task_complete (failed)

```json
{
  "type": "task_complete",
  "task_id": "task-4f9a2c1b",
  "skill_name": "OpenAppSkill",
  "status": "failed",
  "message": "应用不在白名单中",
  "final_observation": {
    "level": "light",
    "screenshot_thumbnail": null,
    "active_window_title": null,
    "data": {},
    "error": {
      "code": "APP_NOT_ALLOWED",
      "detail": "app_name=wechat 未被允许",
      "suggestion": "Phase 2 仅支持 notepad、calc、mspaint"
    },
    "timestamp": 1717891234567
  },
  "total_steps": 1,
  "total_duration_ms": 120
}
```

---

## 永久安全红线

```
1. 不实现 shell_exec
2. 不执行任意用户输入命令
3. 不自动输入密码
4. 不删除文件
5. 不修改系统设置
6. 不访问支付、银行、隐私类页面
```
