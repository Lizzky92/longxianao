"""
app.py — LEBO CLAW / 龙虾脑 FastAPI 主入口

Phase 1:
- POST /api/task: 创建任务，下发 Dummy_Skill 给 Agent
- /ws/agent: Agent WebSocket
- /ws/mobile: 手机端 WebSocket
- /: 返回前端静态页面

Phase 2:
- POST /api/task: 使用 skill_dispatcher 分发任务
- 状态流转: TASK_CREATED → DISPATCHING_TO_AGENT → RUNNING → COMPLETED / FAILED
"""

import json
import logging
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from gateway import agent_handler, mobile_manager, broadcast_to_mobile
from session_manager import session_manager
from skill_dispatcher import build_skill_call

# ── 日志配置 ──────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("lebo-claw")

# ── FastAPI 实例 ──────────────────────────────────────────────────
app = FastAPI(title="LEBO CLAW / 龙虾脑", version="0.2.0")

# ── 前端静态文件 ──────────────────────────────────────────────────
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

if FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend")
    logger.info("前端静态目录已挂载: %s", FRONTEND_DIR)
else:
    logger.warning("前端静态目录不存在: %s", FRONTEND_DIR)


# ── HTTP 路由 ─────────────────────────────────────────────────────

@app.get("/")
async def root():
    """返回前端页面。"""
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        content = index_path.read_text(encoding="utf-8")
        return HTMLResponse(content=content)
    return HTMLResponse(content="<h1>LEBO CLAW / 龙虾脑</h1><p>前端文件未找到</p>")


@app.post("/api/task")
async def create_task(request: Request):
    """创建任务并下发给 Windows Agent。

    Phase 2: 使用 skill_dispatcher 根据用户输入选择 Skill。
    """
    body = await request.json()
    user_input = body.get("user_input", "").strip()
    if not user_input:
        raise HTTPException(status_code=400, detail="user_input 不能为空")

    # 检查 Agent 是否在线
    if not session_manager.is_agent_online():
        logger.warning("Agent 不在线，拒绝任务: %s", user_input)
        return {
            "ok": False,
            "message": "Windows Agent 未连接",
        }

    # 创建 task_id (UUID4)
    task_id = f"task-{uuid.uuid4().hex[:8]}"
    session_manager.create_task(task_id, user_input)

    # Phase 2: 使用 skill_dispatcher 分发
    skill_call = build_skill_call(task_id, user_input)

    # 通过 Agent WebSocket 下发
    sent = await agent_handler.send_json(skill_call)
    if not sent:
        return {
            "ok": False,
            "message": "Windows Agent 未连接",
        }

    # 更新任务状态为 DISPATCHING_TO_AGENT
    session_manager.update_task(task_id, "DISPATCHING_TO_AGENT")

    logger.info(
        "任务已下发: task_id=%s skill=%s params=%s",
        task_id, skill_call["skill_name"], skill_call["params"],
    )

    return {
        "ok": True,
        "task_id": task_id,
        "message": "任务已创建，已下发给 Windows Agent",
    }


@app.get("/api/task/{task_id}")
async def get_task(task_id: str):
    """查询任务状态。"""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"ok": True, "task": task}


# ── WebSocket 路由 ────────────────────────────────────────────────

@app.websocket("/ws/agent")
async def ws_agent(ws: WebSocket):
    """Agent WebSocket 连接。"""
    await agent_handler.handle(ws)


@app.websocket("/ws/mobile")
async def ws_mobile(ws: WebSocket):
    """手机端 WebSocket 连接。"""
    await mobile_manager.add(ws)
    try:
        # 连接成功后立即发送当前 Agent 状态
        agent_status = session_manager.get_agent_status()
        await ws.send_text(json.dumps({
            "type": "agent_status",
            "status": agent_status["status"],
            "agent_id": agent_status.get("agent_id") or "",
        }))

        while True:
            try:
                data = await ws.receive_text()
                # 手机端可能发送 ping 等
                _ = json.loads(data)
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error("手机端 WebSocket 异常: %s", e)
    finally:
        mobile_manager.remove(ws)


# ── 启动事件 ──────────────────────────────────────────────────────

@app.on_event("startup")
async def startup():
    logger.info("LEBO CLAW / 龙虾脑 后端已启动 (Phase 2)")
    logger.info("前端目录: %s", FRONTEND_DIR)
    logger.info("Agent WebSocket: /ws/agent")
    logger.info("Mobile WebSocket: /ws/mobile")
    logger.info("API: POST /api/task")
