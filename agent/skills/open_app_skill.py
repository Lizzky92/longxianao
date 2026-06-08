"""
open_app_skill.py — OpenAppSkill

安全打开 Windows 白名单应用。
"""

import logging

from .base import BaseSkill
from .context import SkillContext
from tools.apps import app_open

logger = logging.getLogger(__name__)


class OpenAppSkill(BaseSkill):
    """OpenAppSkill — 打开白名单 Windows 应用。"""

    name = "OpenAppSkill"

    async def run(self, ctx: SkillContext) -> None:
        app_name = ctx.params.get("app_name", "")

        # 步骤 1: 发起打开应用
        await ctx.reporter.send_step_update(
            step_index=1,
            step_name="打开应用",
            status="doing",
            message=f"正在发起打开应用：{app_name}",
            progress={"current_step": 1, "estimated_total_steps": 1, "percentage": 50},
        )

        # 执行工具
        result = app_open(app_name)

        if result.status == "success":
            await ctx.reporter.send_step_update(
                step_index=1,
                step_name="打开应用",
                status="done",
                message=result.message,
                progress={"current_step": 1, "estimated_total_steps": 1, "percentage": 100},
            )

            await ctx.reporter.send_task_complete(
                status="success",
                message="应用打开任务已发起",
                final_observation=ctx.reporter.build_observation(
                    data={"app_name": app_name, "executable": result.data.get("executable")},
                ),
                total_steps=1,
            )
        else:
            await ctx.reporter.send_step_update(
                step_index=1,
                step_name="打开应用",
                status="failed",
                message=result.message,
                progress={"current_step": 1, "estimated_total_steps": 1, "percentage": 100},
            )

            await ctx.reporter.send_task_complete(
                status="failed",
                message=result.message,
                final_observation=ctx.reporter.build_observation(
                    data={"app_name": app_name},
                    error=result.error,
                ),
                total_steps=1,
            )

        logger.info("OpenAppSkill 完成: task=%s status=%s", ctx.task_id, result.status)
