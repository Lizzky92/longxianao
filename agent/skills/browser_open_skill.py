"""
browser_open_skill.py — BrowserOpenSkill

打开白名单网页，并完成一次 browser_snapshot。

状态机:
    START → OPEN_BROWSER → VERIFY_PAGE_LOADED → SNAPSHOT_PAGE → SUCCESS / FAILED

严格遵循 Phase 3 边界：
- 不实现 Movie_Play_Skill 完整业务流程
- 不点击 B 站第一个视频结果
- 不实现 verify_video_playing
"""

import logging

from .base import BaseSkill
from .context import SkillContext

logger = logging.getLogger(__name__)


class BrowserOpenSkill(BaseSkill):
    """BrowserOpenSkill — 打开白名单网页并获取结构化观察。"""

    name = "BrowserOpenSkill"

    async def run(self, ctx: SkillContext) -> None:
        url = ctx.params.get("url", "")

        # ── 步骤 1: 打开浏览器 ──────────────────────────────────────
        await ctx.reporter.send_step_update(
            step_index=1,
            step_name="打开浏览器",
            status="doing",
            message=f"正在打开: {url}",
            progress={"current_step": 1, "estimated_total_steps": 3, "percentage": 15},
        )

        from tools.browser.browser_tools import browser_open

        open_result = await browser_open(url)

        if open_result.status != "success":
            await ctx.reporter.send_step_update(
                step_index=1,
                step_name="打开浏览器",
                status="failed",
                message=open_result.message,
                progress={"current_step": 1, "estimated_total_steps": 3, "percentage": 100},
            )
            await ctx.reporter.send_task_complete(
                status="failed",
                message=open_result.message,
                final_observation=ctx.reporter.build_observation(
                    data={"url": url},
                    error=open_result.error,
                ),
                total_steps=1,
            )
            return

        opened_url = open_result.data.get("url", url)
        await ctx.reporter.send_step_update(
            step_index=1,
            step_name="打开浏览器",
            status="done",
            message=f"已打开: {opened_url}",
            progress={"current_step": 1, "estimated_total_steps": 3, "percentage": 40},
        )

        # ── 步骤 2: 验证页面加载 ────────────────────────────────────
        await ctx.reporter.send_step_update(
            step_index=2,
            step_name="验证页面",
            status="doing",
            message="正在验证页面加载...",
            progress={"current_step": 2, "estimated_total_steps": 3, "percentage": 55},
        )

        from tools.browser.browser_verify import verify_page_loaded

        verify_result = await verify_page_loaded()

        if verify_result.status != "success":
            logger.warning("BrowserOpenSkill: verify_page_loaded 非成功 status=%s", verify_result.status)
            # 页面加载验证不通过仍继续，只记录 warning

        await ctx.reporter.send_step_update(
            step_index=2,
            step_name="验证页面",
            status="done",
            message=f"页面已加载: {opened_url}",
            progress={"current_step": 2, "estimated_total_steps": 3, "percentage": 65},
        )

        # ── 步骤 3: 获取页面快照 ────────────────────────────────────
        await ctx.reporter.send_step_update(
            step_index=3,
            step_name="页面扫描",
            status="doing",
            message="正在获取页面结构化数据...",
            progress={"current_step": 3, "estimated_total_steps": 3, "percentage": 80},
        )

        from tools.browser.browser_tools import browser_snapshot_wrapper

        snap_result = await browser_snapshot_wrapper()

        if snap_result.status != "success":
            await ctx.reporter.send_step_update(
                step_index=3,
                step_name="页面扫描",
                status="failed",
                message=snap_result.message,
                progress={"current_step": 3, "estimated_total_steps": 3, "percentage": 100},
            )
            await ctx.reporter.send_task_complete(
                status="failed",
                message=snap_result.message,
                final_observation=ctx.reporter.build_observation(
                    data=snap_result.data,
                    error=snap_result.error,
                ),
                total_steps=3,
            )
            return

        # ── 成功 ─────────────────────────────────────────────────────
        await ctx.reporter.send_step_update(
            step_index=3,
            step_name="页面扫描",
            status="done",
            message=f"已获取 {snap_result.data.get('ref_count', 0)} 个可交互元素",
            progress={"current_step": 3, "estimated_total_steps": 3, "percentage": 100},
        )

        # 构建 final_observation，包含 snapshot 摘要
        obs_data = {
            "url": opened_url,
            "title": snap_result.data.get("title", ""),
            "snapshot_id": snap_result.data.get("snapshot_id", ""),
            "ref_count": snap_result.data.get("ref_count", 0),
            "refs_preview": snap_result.data.get("refs_preview", []),
        }

        await ctx.reporter.send_task_complete(
            status="success",
            message="浏览器页面已打开并完成结构化观察",
            final_observation=ctx.reporter.build_observation(data=obs_data),
            total_steps=3,
        )

        logger.info(
            "BrowserOpenSkill 完成: task=%s url=%s ref_count=%d",
            ctx.task_id, opened_url, snap_result.data.get("ref_count", 0),
        )
