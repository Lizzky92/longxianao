"""
skill_registry.py — Skill 注册表

根据 skill_name 查找并返回 Skill 实例。
找不到时返回 None，由调用方处理异常闭环。
"""

import logging

from skills.dummy_skill import DummySkill
from skills.open_url_skill import OpenUrlSkill
from skills.open_app_skill import OpenAppSkill
from skills.system_status_skill import SystemStatusSkill
from skills.unsupported_target_skill import UnsupportedTargetSkill
from skills.browser_open_skill import BrowserOpenSkill
from skills.browser_smoke_test_skill import BrowserSmokeTestSkill

logger = logging.getLogger(__name__)

# Phase 2 + Phase 3 支持的 Skill 列表
SKILL_REGISTRY = {
    "Dummy_Skill": DummySkill(),
    "OpenUrlSkill": OpenUrlSkill(),
    "OpenAppSkill": OpenAppSkill(),
    "SystemStatusSkill": SystemStatusSkill(),
    "UnsupportedTargetSkill": UnsupportedTargetSkill(),
    "BrowserOpenSkill": BrowserOpenSkill(),
    "BrowserSmokeTestSkill": BrowserSmokeTestSkill(),
}


def get_skill(skill_name: str):
    """根据 skill_name 查找 Skill 实例。

    Args:
        skill_name: Skill 名称，例如 "OpenUrlSkill"。

    Returns:
        BaseSkill 实例，或 None（未找到时）。
    """
    skill = SKILL_REGISTRY.get(skill_name)
    if skill is None:
        logger.warning("Skill 未找到: %s", skill_name)
    return skill


def get_registered_skill_names() -> list[str]:
    """返回所有已注册的 Skill 名称列表。"""
    return list(SKILL_REGISTRY.keys())
