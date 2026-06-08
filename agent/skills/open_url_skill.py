"""
open_url_skill.py — OpenUrlSkill

使用系统默认浏览器安全打开 URL。
"""

import logging

from .base import BaseSkill
from .context import SkillContext
from tools.system_url import system_open_url

logger = logging.getLogger(__name__)


class OpenUrlSkill(BaseSkill):
    """OpenUrlSkill — 使用系统默认浏览器打开指定 URL。"""

    name = "OpenUrlSkill"

    async def run(self, ctx: SkillContext) -> None:
        url = ctx.params.get("url", "")

        # 步骤 1: 发起打开网页
        await ctx.reporter.send_step_update(
            step_index=1,
            step_name="打开网页",
            status="doing",
            message=f"正在发起打开网页：{url}",
            progress={"current_step": 1, "estimated_total_steps": 1, "percentage": 50},
        )

        # 执行工具
        result = system_open_url(url)

        if result.status == "success":
            await ctx.reporter.send_step_update(
                step_index=1,
                step_name="打开网页",
                status="done",
                message=result.message,
                progress={"current_step": 1, "estimated_total_steps": 1, "percentage": 100},
            )

            await ctx.reporter.send_task_complete(
                status="success",
                message="网页打开任务已发起",
                final_observation=ctx.reporter.build_observation(
                    data={"url": url},
                ),
                total_steps=1,
            )
        else:
            await ctx.reporter.send_step_update(
                step_index=1,
                step_name="打开网页",
                status="failed",
                message=result.message,
                progress={"current_step": 1, "estimated_total_steps": 1, "percentage": 100},
            )

            await ctx.reporter.send_task_complete(
                status="failed",
                message=result.message,
                final_observation=ctx.reporter.build_observation(
                    data={"url": url},
                    error=result.error,
                ),
                total_steps=1,
            )

        logger.info("OpenUrlSkill 完成: task=%s status=%s", ctx.task_id, result.status)
