"""
unsupported_target_skill.py — UnsupportedTargetSkill

处理 Phase 2 尚未实现但属于最终目标场景的用户输入。
不静默失败，不经过 Dummy_Skill，明确告知用户当前阶段限制。
"""

import logging

from .base import BaseSkill
from .context import SkillContext

logger = logging.getLogger(__name__)


class UnsupportedTargetSkill(BaseSkill):
    """UnsupportedTargetSkill — 告知用户该能力尚在后续阶段实现。"""

    name = "UnsupportedTargetSkill"

    async def run(self, ctx: SkillContext) -> None:
        target = ctx.params.get("target", "unknown")
        planned_phase = ctx.params.get("planned_phase", "后续阶段")

        messages = {
            "movie_play": "搜索热门电影并播放视频的功能将在 Phase 3（Browser Tools）和 Phase 4（Movie_Play_Skill）中实现",
            "meeting": "腾讯会议控制功能将在 Phase 5（Desktop Tools）和 Phase 6（Meeting Skills）中实现",
        }

        detail = messages.get(
            target,
            f"Phase 2 尚未实现该能力（target={target}），计划在 {planned_phase} 中实现",
        )

        suggestion_text = (
            f"请在 {planned_phase} 实现对应能力后再支持"
            if planned_phase != "后续阶段"
            else "请等待后续阶段实现"
        )

        # 步骤 1: 说明情况
        await ctx.reporter.send_step_update(
            step_index=1,
            step_name="能力检查",
            status="failed",
            message=detail,
            progress={"current_step": 1, "estimated_total_steps": 1, "percentage": 100},
        )

        # 返回失败
        await ctx.reporter.send_task_complete(
            status="failed",
            message=f"当前阶段不支持：{detail}",
            final_observation=ctx.reporter.build_observation(
                data={
                    "target": target,
                    "planned_phase": planned_phase,
                },
                error={
                    "code": "TARGET_NOT_SUPPORTED_IN_PHASE2",
                    "detail": detail,
                    "suggestion": suggestion_text,
                },
            ),
            total_steps=1,
        )

        logger.info(
            "UnsupportedTargetSkill 完成: task=%s target=%s phase=%s",
            ctx.task_id, target, planned_phase,
        )
