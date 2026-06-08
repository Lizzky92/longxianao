"""
session_manager.py — LEBO CLAW / 龙虾脑 内存会话管理

Phase 1: 内存态 Session Manager
- 保存 task 状态
- 记录 Agent 在线状态
- 支持 update_task 状态流转

Phase 2: 状态名对齐 AGENTS.md
- TASK_CREATED → DISPATCHING_TO_AGENT → RUNNING → COMPLETED / FAILED
"""

import logging
import time

logger = logging.getLogger(__name__)


class SessionManager:
    """内存会话管理器，管理任务状态和 Agent 在线状态。"""

    def __init__(self):
        self.tasks: dict = {}
        self.agent_status: str = "offline"
        self.agent_id: str | None = None
        self.agent_info: dict = {}

    # ── Agent 状态 ──────────────────────────────────────────────

    def set_agent_online(self, agent_id: str, agent_info: dict | None = None) -> None:
        self.agent_status = "online"
        self.agent_id = agent_id
        self.agent_info = agent_info or {}
        logger.info("Agent 上线: %s", agent_id)

    def set_agent_offline(self) -> None:
        self.agent_status = "offline"
        old_id = self.agent_id
        self.agent_id = None
        self.agent_info = {}
        logger.info("Agent 离线: %s", old_id)

    def is_agent_online(self) -> bool:
        return self.agent_status == "online"

    def get_agent_status(self) -> dict:
        return {
            "status": self.agent_status,
            "agent_id": self.agent_id,
        }

    # ── 任务管理 ────────────────────────────────────────────────

    def create_task(self, task_id: str, user_input: str) -> dict:
        task = {
            "task_id": task_id,
            "user_input": user_input,
            "status": "TASK_CREATED",
            "skill_name": None,
            "messages": [],
            "created_at": int(time.time() * 1000),
            "updated_at": int(time.time() * 1000),
            "completed_at": None,
        }
        self.tasks[task_id] = task
        logger.info("任务已创建: %s | user_input=%s", task_id, user_input)
        return task

    def update_task(self, task_id: str, new_status: str, **extra) -> dict | None:
        task = self.tasks.get(task_id)
        if not task:
            logger.warning("update_task 失败: task_id=%s 不存在", task_id)
            return None

        task["status"] = new_status
        task["updated_at"] = int(time.time() * 1000)

        if "message" in extra:
            task["messages"].append({
                "status": new_status,
                "message": extra["message"],
                "timestamp": int(time.time() * 1000),
            })
        if "skill_name" in extra:
            task["skill_name"] = extra["skill_name"]

        if new_status in ("COMPLETED", "FAILED", "CANCELLED"):
            task["completed_at"] = int(time.time() * 1000)

        logger.info("任务状态更新: %s → %s", task_id, new_status)
        return task

    def get_task(self, task_id: str) -> dict | None:
        return self.tasks.get(task_id)

    def get_all_tasks(self) -> list[dict]:
        return list(self.tasks.values())


# 全局单例
session_manager = SessionManager()
