"""
base.py — Skill 抽象基类

所有 Phase 2 Skill 必须继承 BaseSkill 并实现 run 方法。
"""

from abc import ABC, abstractmethod

from .context import SkillContext


class BaseSkill(ABC):
    """Skill 抽象基类。

    每个 Skill 是一个确定性状态机，不包含 LLM 推理。
    """

    name: str

    @abstractmethod
    async def run(self, ctx: SkillContext) -> None:
        """执行 Skill。

        Args:
            ctx: Skill 执行上下文，包含参数、reporter、agent_core 等。

        实现要求：
        1. 通过 ctx.reporter.send_step_update(...) 回传步骤
        2. 通过 ctx.reporter.send_task_complete(...) 回传最终结果
        3. 不得直接操作 WebSocket
        4. 不得调用 LLM
        """
        raise NotImplementedError
