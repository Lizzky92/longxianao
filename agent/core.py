"""
core.py — LEBO CLAW / 龙虾脑 Agent Core 最小状态机

Phase 1:
- 定义 agent_id、hostname、os_version、status、capabilities
- build_register_message()
- build_heartbeat_message()

Phase 2:
- 更新 capabilities 包含 Phase 2 Skills 和 Tools
- 移除 handle_skill_call（路由逻辑移入 websocket_client.py）
- 纯状态管理

严格禁止：
- LLM 推理
- ReAct 循环
- 长期记忆
- 任务规划
- 用户意图理解
"""

import logging
import platform
import time
import uuid

logger = logging.getLogger(__name__)


class AgentCore:
    """Agent Core，管理 Agent 状态和消息构建。"""

    def __init__(self):
        self.agent_id: str = f"win-agent-{uuid.uuid4().hex[:6]}"
        self.hostname: str = platform.node() or "unknown"
        self.os_version: str = f"{platform.system()} {platform.release()}"
        self.status: str = "idle"  # idle | executing | waiting_human | failed
        self.current_task_id: str | None = None
        # Phase 2 + Phase 3: 更新 capabilities
        self.capabilities: dict = {
            "skills": [
                "Dummy_Skill",
                "OpenUrlSkill",
                "OpenAppSkill",
                "SystemStatusSkill",
                "UnsupportedTargetSkill",
                "BrowserOpenSkill",
                "BrowserSmokeTestSkill",
            ],
            "tools": [
                "system_open_url",
                "app_open",
                "system_status_snapshot",
                "browser_open",
                "browser_snapshot",
                "browser_click_ref",
                "browser_type_ref",
                "browser_press_key",
            ],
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
