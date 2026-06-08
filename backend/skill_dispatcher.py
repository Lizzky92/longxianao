"""
skill_dispatcher.py — LEBO CLAW / 龙虾脑 后端规则分发器

Phase 2:
- 根据用户输入构造 skill_call
- 基于规则匹配，不接入 LLM
- 对电影/会议等目标场景分发到 UnsupportedTargetSkill
"""

import re
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def normalize_user_input(user_input: str) -> str:
    """输入归一化：去空格、去标点、转小写。"""
    text = (user_input or "").strip().lower()
    text = re.sub(r"[\s　]+", "", text)
    text = re.sub(r"[。 ，,\.！!？?：:；;、]", "", text)
    return text


def build_skill_call(task_id: str, user_input: str) -> Dict[str, Any]:
    """根据 user_input 构造标准 skill_call。

    Args:
        task_id: UUID 格式任务 ID。
        user_input: 用户原始输入。

    Returns:
        dict: 符合 Phase 2 协议的 skill_call 消息。
    """
    cleaned = normalize_user_input(user_input)
    skill_name = "Dummy_Skill"
    params: Dict[str, Any] = {}

    # ── OpenUrlSkill 匹配 ──────────────────────────────────────────
    if "百度" in cleaned or "baidu" in cleaned:
        skill_name = "OpenUrlSkill"
        params = {"url": "https://www.baidu.com"}

    elif "必应" in cleaned or "bing" in cleaned:
        skill_name = "OpenUrlSkill"
        params = {"url": "https://www.bing.com"}

    # ── OpenAppSkill 匹配 ──────────────────────────────────────────
    elif "记事本" in cleaned or "notepad" in cleaned:
        skill_name = "OpenAppSkill"
        params = {"app_name": "notepad"}

    elif "计算器" in cleaned or "calc" in cleaned or "calculator" in cleaned:
        skill_name = "OpenAppSkill"
        params = {"app_name": "calc"}

    elif "画图" in cleaned or "paint" in cleaned or "mspaint" in cleaned:
        skill_name = "OpenAppSkill"
        params = {"app_name": "mspaint"}

    # ── SystemStatusSkill 匹配 ─────────────────────────────────────
    elif "电脑状态" in cleaned or "系统状态" in cleaned or "查看状态" in cleaned:
        skill_name = "SystemStatusSkill"
        params = {}

    # ── Phase 3: BrowserOpenSkill ──────────────────────────────────
    elif ("哔哩哔哩" in cleaned or "bilibili" in cleaned
          or "b站" in cleaned):
        skill_name = "BrowserOpenSkill"
        params = {"url": "https://www.bilibili.com"}

    # ── Phase 3: BrowserSmokeTestSkill ─────────────────────────────
    elif ("测试浏览器搜索" in cleaned or "测试b站搜索" in cleaned
          or "测试bilibili" in cleaned or "smoke" in cleaned
          or "浏览器搜索" in cleaned):
        skill_name = "BrowserSmokeTestSkill"
        params = {"url": "https://www.bilibili.com", "keyword": "热门电影预告片"}

    # ── UnsupportedTargetSkill: 电影播放 (Phase 4) ────────────────
    elif ("热门电影" in cleaned or "播放视频" in cleaned or "搜索电影" in cleaned
          or "播放电影" in cleaned or "看电影" in cleaned):
        skill_name = "UnsupportedTargetSkill"
        params = {"target": "movie_play", "planned_phase": "Phase 4"}

    # ── UnsupportedTargetSkill: 腾讯会议 (Phase 5/6) ──────────────
    elif ("腾讯会议" in cleaned or "加入会议" in cleaned or "创建会议" in cleaned
          or "会议码" in cleaned or "快速会议" in cleaned or "开会" in cleaned):
        skill_name = "UnsupportedTargetSkill"
        params = {"target": "meeting", "planned_phase": "Phase 5 / Phase 6"}

    # ── 其他 → Dummy_Skill ─────────────────────────────────────────

    logger.info(
        "技能分发: user_input=%s → skill=%s params=%s",
        user_input, skill_name, params,
    )

    return {
        "type": "skill_call",
        "task_id": task_id,
        "skill_name": skill_name,
        "params": params,
        "observation_level": "light",
        "timeout_ms": 60000,
    }
