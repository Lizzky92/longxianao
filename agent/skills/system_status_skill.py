"""
system_status_skill.py — SystemStatusSkill

查询系统与 Agent 运行状态并回传。
"""

import logging

from .base import BaseSkill
from .context import SkillContext
from tools.system_status import system_status_snapshot

logger = logging.getLogger(__name__)


class SystemStatusSkill(BaseSkill):
    """SystemStatusSkill — 获取系统与 Agent 运行状态。"""

    name = "SystemStatusSkill"

    async def run(self, ctx: SkillContext) -> None:
        # 步骤 1: 获取状态
        await ctx.reporter.send_step_update(
            step_index=1,
            step_name="获取系统状态",
            status="doing",
            message="正在获取系统状态...",
            progress={"current_step": 1, "estimated_total_steps": 1, "percentage": 50},
        )

        # 执行工具
        result = system_status_snapshot(ctx.agent_core)

        if result.status == "success":
            await ctx.reporter.send_step_update(
                step_index=1,
                step_name="获取系统状态",
                status="done",
                message="系统状态获取成功",
                progress={"current_step": 1, "estimated_total_steps": 1, "percentage": 100},
            )

            await ctx.reporter.send_task_complete(
                status="success",
                message="系统状态获取成功",
                final_observation=ctx.reporter.build_observation(
                    data=result.data,
                ),
                total_steps=1,
            )
        else:
            await ctx.reporter.send_step_update(
                step_index=1,
                step_name="获取系统状态",
                status="failed",
                message=result.message,
                progress={"current_step": 1, "estimated_total_steps": 1, "percentage": 100},
            )

            await ctx.reporter.send_task_complete(
                status="failed",
                message=result.message,
                final_observation=ctx.reporter.build_observation(
                    data={},
                    error=result.error,
                ),
                total_steps=1,
            )

        logger.info("SystemStatusSkill 完成: task=%s status=%s", ctx.task_id, result.status)
