"""
dummy_skill.py — Dummy_Skill

保留 Phase 1 的模拟执行行为，改造为 BaseSkill 子类。
仍然回传 3 条 step_update 和 1 条 task_complete。
"""

import asyncio
import logging

from .base import BaseSkill
from .context import SkillContext

logger = logging.getLogger(__name__)


class DummySkill(BaseSkill):
    """Dummy_Skill — 模拟执行，用于测试通信闭环。"""

    name = "Dummy_Skill"

    async def run(self, ctx: SkillContext) -> None:
        """模拟多步执行流程，保持与 Phase 1 行为一致。"""
        user_input = ctx.params.get("user_input", "未知任务")

        steps = [
            (1, "收到指令", "已收到指令，正在解析任务"),
            (2, "模拟执行", f"正在模拟执行: {user_input}"),
            (3, "执行中", "任务处理中，请稍候..."),
        ]

        for i, (step_index, step_name, message) in enumerate(steps):
            progress = {
                "current_step": i + 1,
                "estimated_total_steps": len(steps),
                "percentage": int(((i + 1) / len(steps)) * 100),
            }
            await ctx.reporter.send_step_update(
                step_index=step_index,
                step_name=step_name,
                status="done",
                message=message,
                progress=progress,
            )
            await asyncio.sleep(0.5)

        await asyncio.sleep(0.5)

        await ctx.reporter.send_task_complete(
            status="success",
            message="模拟任务已完成",
            final_observation=ctx.reporter.build_observation(),
            total_steps=len(steps),
        )

        logger.info("Dummy_Skill 完成: task=%s", ctx.task_id)
