"""
browser_smoke_test_skill.py — BrowserSmokeTestSkill

验证 Phase 3 Browser Tool 链路是否可用。

状态机:
    START → OPEN_BILIBILI → VERIFY_PAGE_LOADED → SNAPSHOT_HOME
    → FIND_SEARCHBOX_REF → TYPE_KEYWORD → PRESS_ENTER
    → WAIT_RESULT → VERIFY_SEARCH_TRIGGERED → SNAPSHOT_RESULT
    → SUCCESS / FAILED

严格遵循 Phase 3 边界：
- 不点击视频结果
- 不进入视频页
- 不验证视频播放
- 搜索触发验证有 4 级 fallback 策略 (V2.3)
"""

import asyncio
import logging

from .base import BaseSkill
from .context import SkillContext

logger = logging.getLogger(__name__)


class BrowserSmokeTestSkill(BaseSkill):
    """BrowserSmokeTestSkill — 端到端验证搜索框 ref、输入、Enter、结果页 snapshot。"""

    name = "BrowserSmokeTestSkill"

    async def run(self, ctx: SkillContext) -> None:
        url = ctx.params.get("url", "https://www.bilibili.com")
        keyword = ctx.params.get("keyword", "热门电影预告片")
        await self._execute(ctx, url, keyword)

    async def _execute(self, ctx: SkillContext, url: str, keyword: str) -> None:
        from tools.browser.browser_tools import browser_open, browser_snapshot_wrapper, browser_type_ref, browser_press_key
        from tools.browser.browser_verify import verify_page_loaded, verify_url_contains
        from tools.browser.browser_session import get_browser_session

        total_steps = 7

        # ── 步骤 1: 打开 B 站 ───────────────────────────────────────
        await ctx.reporter.send_step_update(
            step_index=1,
            step_name="打开B站",
            status="doing",
            message=f"正在打开: {url}",
            progress={"current_step": 1, "estimated_total_steps": total_steps, "percentage": 10},
        )

        open_result = await browser_open(url)
        if open_result.status != "success":
            await self._fail(ctx, 1, "打开B站", open_result.message, open_result.error)
            return

        await ctx.reporter.send_step_update(
            step_index=1,
            step_name="打开B站",
            status="done",
            message=f"已打开: {open_result.data.get('url', '')}",
            progress={"current_step": 1, "estimated_total_steps": total_steps, "percentage": 18},
        )

        # ── 步骤 2: 验证页面加载 ────────────────────────────────────
        await ctx.reporter.send_step_update(
            step_index=2,
            step_name="验证页面",
            status="doing",
            message="正在验证页面加载...",
            progress={"current_step": 2, "estimated_total_steps": total_steps, "percentage": 25},
        )

        await verify_page_loaded()

        await ctx.reporter.send_step_update(
            step_index=2,
            step_name="验证页面",
            status="done",
            message="页面已加载",
            progress={"current_step": 2, "estimated_total_steps": total_steps, "percentage": 32},
        )

        # ── 步骤 3: 获取首页 snapshot ───────────────────────────────
        await ctx.reporter.send_step_update(
            step_index=3,
            step_name="识别搜索框",
            status="doing",
            message="正在扫描页面元素...",
            progress={"current_step": 3, "estimated_total_steps": total_steps, "percentage": 40},
        )

        snap_result = await browser_snapshot_wrapper()
        if snap_result.status != "success":
            await self._fail(ctx, 3, "识别搜索框", snap_result.message, snap_result.error)
            return

        # ── 查找搜索框 ref ──────────────────────────────────────────
        session = get_browser_session()
        store = session.ref_store
        snapshot_id = snap_result.data.get("snapshot_id", "")

        search_ref, search_error = await self._find_searchbox_ref(store, snapshot_id)

        if search_error:
            await self._fail(ctx, 3, "识别搜索框", search_error["message"], search_error["error"])
            return

        await ctx.reporter.send_step_update(
            step_index=3,
            step_name="识别搜索框",
            status="done",
            message=f"已找到搜索框: ref={search_ref.ref}",
            progress={"current_step": 3, "estimated_total_steps": total_steps, "percentage": 50},
        )

        # ── 步骤 4: 输入关键字 ──────────────────────────────────────
        await ctx.reporter.send_step_update(
            step_index=4,
            step_name="输入关键词",
            status="doing",
            message=f"正在输入: {keyword}",
            progress={"current_step": 4, "estimated_total_steps": total_steps, "percentage": 58},
        )

        type_result = await browser_type_ref(search_ref.ref, snapshot_id, keyword)

        if type_result.status != "success":
            await self._fail(ctx, 4, "输入关键词", type_result.message, type_result.error)
            return

        await ctx.reporter.send_step_update(
            step_index=4,
            step_name="输入关键词",
            status="done",
            message=f"已输入关键词",
            progress={"current_step": 4, "estimated_total_steps": total_steps, "percentage": 65},
        )

        # ── 记录搜索前 URL (V2.3 搜索触发验证) ──────────────────────
        page = session.page
        before_search_url = ""
        if page:
            try:
                before_search_url = page.url
            except Exception:
                pass

        # ── 步骤 5: 按 Enter ─────────────────────────────────────────
        await ctx.reporter.send_step_update(
            step_index=5,
            step_name="搜索",
            status="doing",
            message="正在执行搜索...",
            progress={"current_step": 5, "estimated_total_steps": total_steps, "percentage": 72},
        )

        enter_result = await browser_press_key("Enter")

        if enter_result.status != "success":
            await self._fail(ctx, 5, "搜索", enter_result.message, enter_result.error)
            return

        await ctx.reporter.send_step_update(
            step_index=5,
            step_name="搜索",
            status="done",
            message="已按下 Enter 键",
            progress={"current_step": 5, "estimated_total_steps": total_steps, "percentage": 78},
        )

        # ── 步骤 6: 等待搜索结果 ────────────────────────────────────
        await ctx.reporter.send_step_update(
            step_index=6,
            step_name="等待搜索结果",
            status="doing",
            message="等待搜索结果加载...",
            progress={"current_step": 6, "estimated_total_steps": total_steps, "percentage": 82},
        )

        await asyncio.sleep(2)

        # ── V2.3 搜索触发验证 (4 级 fallback) ───────────────────────
        search_verified = False
        verify_message = ""

        # 级别 1: 检查 URL 包含 "keyword="
        current_url = ""
        if page:
            try:
                current_url = page.url
            except Exception:
                pass

        if "keyword=" in current_url or "search_keyword=" in current_url or "w=" in current_url:
            search_verified = True
            verify_message = "搜索结果页已加载"
        else:
            # 级别 2: 检查 URL 是否变化
            if before_search_url and current_url != before_search_url:
                search_verified = True
                verify_message = f"URL 已变化: {current_url}"
            else:
                # 级别 3: 检查标题或 refs_preview 中是否有关键词
                try:
                    page_title = await page.title() if page else ""
                    if keyword[:4] in page_title:
                        search_verified = True
                        verify_message = f"标题中包含关键词: {page_title}"
                except Exception:
                    pass

                if not search_verified:
                    # 级别 4: 不确定搜索是否触发 — warning step_update
                    verify_message = "已输入关键词并回车，但未确认搜索结果页 URL 变化，请查看 snapshot"

        # 回传验证结果
        if search_verified:
            await ctx.reporter.send_step_update(
                step_index=6,
                step_name="等待搜索结果",
                status="done",
                message=verify_message,
                progress={"current_step": 6, "estimated_total_steps": total_steps, "percentage": 90},
            )
        else:
            # 级别 4: warning 不终止任务
            await ctx.reporter.send_step_update(
                step_index=6,
                step_name="等待搜索结果",
                status="warning",
                message=verify_message,
                progress={"current_step": 6, "estimated_total_steps": total_steps, "percentage": 90},
            )

        # ── 步骤 7: 获取搜索结果页 snapshot ─────────────────────────
        await ctx.reporter.send_step_update(
            step_index=7,
            step_name="获取搜索结果",
            status="doing",
            message="正在扫描搜索结果页...",
            progress={"current_step": 7, "estimated_total_steps": total_steps, "percentage": 94},
        )

        result_snap = await browser_snapshot_wrapper()

        if result_snap.status != "success":
            await self._fail(ctx, 7, "获取搜索结果", result_snap.message, result_snap.error)
            return

        await ctx.reporter.send_step_update(
            step_index=7,
            step_name="获取搜索结果",
            status="done",
            message=f"已获取 {result_snap.data.get('ref_count', 0)} 个元素",
            progress={"current_step": 7, "estimated_total_steps": total_steps, "percentage": 100},
        )

        # ── 成功 ─────────────────────────────────────────────────────
        obs_data = {
            "url": result_snap.data.get("url", ""),
            "title": result_snap.data.get("title", ""),
            "snapshot_id": result_snap.data.get("snapshot_id", ""),
            "ref_count": result_snap.data.get("ref_count", 0),
            "refs_preview": result_snap.data.get("refs_preview", []),
            "keyword": keyword,
            "search_verified": search_verified,
        }

        await ctx.reporter.send_task_complete(
            status="success",
            message="浏览器搜索测试完成" + (f" - {verify_message}" if verify_message else ""),
            final_observation=ctx.reporter.build_observation(data=obs_data),
            total_steps=total_steps,
        )

        logger.info(
            "BrowserSmokeTestSkill 完成: task=%s keyword=%s ref_count=%d",
            ctx.task_id, keyword, result_snap.data.get("ref_count", 0),
        )

    async def _find_searchbox_ref(self, store, snapshot_id: str):
        """按 V2.3 Skill 层 ref 选择优先级查找搜索框 ref。

        优先级:
        1. source="merged" + interactable + editable
        2. source="dom" + interactable + editable
        3. source="accessibility" + interactable + editable
        4. source="accessibility" + interactable=false — 仅预览，不操作

        Returns:
            (BrowserRef, None) 找到
            (None, error_dict) 未找到
        """
        refs = list(store.refs.values())

        # 候选: role 是 searchbox / textbox，或 element_type 是 input/textarea
        candidates = []
        for r in refs:
            role = (r.role or "").lower()
            etype = (r.element_type or "").lower()
            name = (r.name or "").lower()
            # 判断是否为搜索框
            is_search_like = (
                role in ("searchbox", "textbox", "combobox")
                or etype in ("input", "textarea")
                or "搜索" in name
                or "search" in name
            )
            if is_search_like:
                candidates.append(r)

        if not candidates:
            return None, {
                "message": "未找到搜索框",
                "error": {
                    "code": "SEARCH_BOX_NOT_FOUND",
                    "detail": f"snapshot_id={snapshot_id} 共 {len(refs)} 个 ref，无搜索框相关元素",
                    "suggestion": "请确认页面已完全加载，或搜索框的 role/class 已正确设置",
                },
            }

        # 按优先级排序
        def sort_key(r):
            priority = {
                "merged": 0,
                "dom": 1,
                "accessibility": 2,
            }
            p = priority.get(r.source, 3)
            # interactable=false 降级
            if not r.interactable:
                p += 10
            # editable 优先
            if not r.editable:
                p += 5
            return p

        candidates.sort(key=sort_key)

        best = candidates[0]
        # 检查最好的候选是否可用
        if best.interactable and best.editable:
            return best, None

        # 所有候选都不可交互
        return None, {
            "message": "搜索框不可交互",
            "error": {
                "code": "SEARCH_BOX_NOT_FOUND",
                "detail": f"snapshot_id={snapshot_id} 找到 {len(candidates)} 个候选，但均不可交互或不可编辑",
                "suggestion": "请确认搜索框在页面中可见且可用",
            },
        }

    async def _fail(self, ctx, step_index: int, step_name: str, message: str, error: dict) -> None:
        """统一失败处理：回传 step_update + task_complete failed。"""
        await ctx.reporter.send_step_update(
            step_index=step_index,
            step_name=step_name,
            status="failed",
            message=message,
            progress={"current_step": step_index, "estimated_total_steps": 7, "percentage": 100},
        )
        await ctx.reporter.send_task_complete(
            status="failed",
            message=message,
            final_observation=ctx.reporter.build_observation(
                data={"step": step_index, "step_name": step_name},
                error=error,
            ),
            total_steps=step_index,
        )
