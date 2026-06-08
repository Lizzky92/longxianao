"""
context.py — SkillContext 与 EventReporter

Skill 不直接依赖 WebSocket，必须通过 SkillContext.reporter 发送事件。
这样可保证：
1. Skill 是确定性执行单元
2. Skill 不关心 WebSocket 通信细节
3. 后续 Phase 3 可以 mock reporter 做单元测试
4. 通信协议升级时不需要修改每个 Skill
"""

import time
from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class SkillContext:
    """Skill 执行上下文。

    Skill 通过此对象获取参数、回传事件、访问 Agent 状态。
    """

    task_id: str
    skill_name: str
    params: Dict[str, Any]
    reporter: "EventReporter"
    agent_core: Any
    start_time_perf: float


class EventReporter:
    """事件上报器。

    total_duration_ms 的计算职责归属于 EventReporter，
    由 send_task_complete 内部自动计算，Skill 不得传入。
    """

    def __init__(
        self,
        websocket_client,
        task_id: str,
        skill_name: str,
        start_time_perf: float,
    ):
        self.websocket_client = websocket_client
        self.task_id = task_id
        self.skill_name = skill_name
        self.start_time_perf = start_time_perf

    async def send_step_update(
        self,
        step_index: int,
        step_name: str,
        status: str,
        message: str,
        progress: Optional[Dict[str, Any]] = None,
    ) -> None:
        """发送步骤更新。"""
        payload = {
            "type": "step_update",
            "task_id": self.task_id,
            "skill_name": self.skill_name,
            "step_index": step_index,
            "step_name": step_name,
            "status": status,
            "message": message,
            "screenshot_thumbnail": None,
            "progress": progress or {
                "current_step": step_index,
                "estimated_total_steps": 1,
                "percentage": 100,
            },
            "timestamp": int(time.time() * 1000),
        }
        await self.websocket_client.send_json(payload)

    def build_observation(
        self,
        data: Optional[Dict[str, Any]] = None,
        error: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """构建统一 observation 外壳。

        Phase 2:
          level: "light"
          screenshot_thumbnail: null
          active_window_title: null
          data: 工具或 Skill 的结果数据
          error: 失败时结构化错误，成功时为 None
          timestamp: 毫秒级 Unix 时间戳
        """
        return {
            "level": "light",
            "screenshot_thumbnail": None,
            "active_window_title": None,
            "data": data or {},
            "error": error,
            "timestamp": int(time.time() * 1000),
        }

    def get_total_duration_ms(self) -> int:
        """基于 start_time_perf 和 time.perf_counter() 自动计算耗时。"""
        return int((time.perf_counter() - self.start_time_perf) * 1000)

    async def send_task_complete(
        self,
        status: str,
        message: str,
        final_observation: Optional[Dict[str, Any]] = None,
        total_steps: int = 1,
    ) -> None:
        """发送任务完成事件。

        Args:
            status: "success" | "failed"
            message: 完成消息
            final_observation: 最终观察数据，默认使用 build_observation()
            total_steps: 总执行步数

        Note:
            total_duration_ms 由本方法内部自动计算，Skill 不得传入。
        """
        payload = {
            "type": "task_complete",
            "task_id": self.task_id,
            "skill_name": self.skill_name,
            "status": status,
            "message": message,
            "final_observation": final_observation or self.build_observation(),
            "total_steps": total_steps,
            "total_duration_ms": self.get_total_duration_ms(),
        }
        await self.websocket_client.send_json(payload)
