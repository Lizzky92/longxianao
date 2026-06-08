"""
core.py — LEBO CLAW / 龙虾脑 Agent Core 最小状态机

Phase 1:
- 定义 agent_id、hostname、os_version、status、capabilities
- build_register_message()
- build_heartbeat_message()
- handle_skill_call() — Dummy_Skill 模拟执行

严格禁止：
- LLM 推理
- ReAct 循环
- 长期记忆
- 任务规划
- 用户意图理解
"""

import asyncio
import logging
import platform
import time
import uuid

logger = logging.getLogger(__name__)


class AgentCore:
    """最小 Agent Core，管理 Agent 状态和消息构建。"""

    def __init__(self):
        self.agent_id: str = f"win-agent-{uuid.uuid4().hex[:6]}"
        self.hostname: str = platform.node() or "unknown"
        self.os_version: str = f"{platform.system()} {platform.release()}"
        self.status: str = "idle"  # idle | executing | waiting_human | failed
        self.current_task_id: str | None = None
        self.capabilities: dict = {
            "skills": ["Dummy_Skill"],
            "tools": [],
            "max_steps_per_task": 20,
        }
        self._running: bool = False
        logger.info(
            "Agent Core 初始化: id=%s hostname=%s os=%s",
            self.agent_id, self.hostname, self.os_version,
        )

    def build_register_message(self) -> dict:
        return {
            "type": "register",
            "agent_id": self.agent_id,
            "hostname": self.hostname,
            "os_version": self.os_version,
            "agent_version": "1.2.2",
            "capabilities": self.capabilities,
        }

    def build_heartbeat_message(self) -> dict:
        return {
            "type": "heartbeat",
            "agent_id": self.agent_id,
            "status": self.status,
            "active_window_title": "",
            "current_task_id": self.current_task_id,
            "timestamp": int(time.time()),
        }

    async def handle_skill_call(self, msg: dict, send_fn) -> None:
        """
        处理 skill_call。
        Phase 1 只实现 Dummy_Skill 模拟执行。

        send_fn: 用于发送消息回云端的异步函数。
        """
        task_id = msg.get("task_id", "unknown")
        skill_name = msg.get("skill_name", "unknown")
        params = msg.get("params", {})

        self.current_task_id = task_id
        self.status = "executing"
        logger.info("收到 skill_call: task=%s skill=%s params=%s", task_id, skill_name, params)

        if skill_name != "Dummy_Skill":
            logger.warning("未知 skill: %s，按 Dummy_Skill 处理", skill_name)

        # Dummy_Skill 模拟执行步骤
        steps = [
            {
                "step_index": 1,
                "step_name": "收到指令",
                "status": "done",
                "message": "已收到指令，正在解析任务",
            },
            {
                "step_index": 2,
                "step_name": "模拟执行",
                "status": "done",
                "message": f"正在模拟执行: {params.get('user_input', '未知任务')}",
            },
            {
                "step_index": 3,
                "step_name": "执行中",
                "status": "done",
                "message": "任务处理中，请稍候...",
            },
        ]

        start_time = time.monotonic()

        # 依次上报 step_update
        for i, step in enumerate(steps):
            progress_percent = int(((i + 1) / len(steps)) * 100)
            step_update = {
                "type": "step_update",
                "task_id": task_id,
                "skill_name": skill_name,
                "step_index": step["step_index"],
                "step_name": step["step_name"],
                "status": step["status"],
                "message": step["message"],
                "screenshot_thumbnail": None,
                "progress": {
                    "current_step": i + 1,
                    "estimated_total_steps": len(steps),
                    "percentage": progress_percent,
                },
                "timestamp": int(time.time() * 1000),
            }

            # 使用 await asyncio.sleep() 模拟耗时，禁止 time.sleep()
            await asyncio.sleep(0.5)
            await send_fn(step_update)
            logger.info("step_update: %s step=%d %s", task_id, step["step_index"], step["step_name"])

        # 模拟额外耗时
        await asyncio.sleep(0.5)

        # 上报 task_complete
        total_duration_ms = int((time.monotonic() - start_time) * 1000)
        task_complete = {
            "type": "task_complete",
            "task_id": task_id,
            "skill_name": skill_name,
            "status": "success",
            "message": "模拟任务已完成",
            "final_observation": {
                "screenshot_thumbnail": None,
                "active_window_title": "",
            },
            "total_steps": len(steps),
            "total_duration_ms": total_duration_ms,
        }

        await send_fn(task_complete)
        logger.info("task_complete: %s 耗时=%dms", task_id, total_duration_ms)

        # 恢复状态
        self.status = "idle"
        self.current_task_id = None
