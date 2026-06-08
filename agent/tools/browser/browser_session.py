"""
browser_session.py — Phase 3: BrowserSession 单例管理

管理 Playwright、browser、context、page 的生命周期。
单 BrowserSession、单 browser、单 context、单 page 模型。
"""

import logging
from typing import Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Playwright

from .browser_refs import BrowserRefStore
from ..tool_result import ToolResult

logger = logging.getLogger(__name__)

MAX_RESTART_FAIL_COUNT = 3


class BrowserSession:
    """浏览器会话单例。

    同一时刻只允许一个 Browser Skill 执行。
    """

    def __init__(self):
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.ref_store = BrowserRefStore()
        self.restart_fail_count: int = 0
        self._headless: bool = False

    # ── 启动与健康检查 ────────────────────────────────────────────

    async def ensure_started(self) -> None:
        """健康检查：如果任何组件不可用则自动重建。"""
        if self.playwright is None or self.browser is None or self.context is None or self.page is None:
            logger.info("browser_start: 首次启动 Chromium")
            await self._start()
            return

        try:
            if self.page.is_closed():
                raise RuntimeError("page closed")
            # 快速检查 page 是否可交互
            _ = await self.page.evaluate("1")
        except Exception as exc:
            logger.warning("browser_restart: 健康检查失败 (%s), 正在重建...", exc)
            await self._restart()

    async def _start(self) -> None:
        """启动 Playwright + Chromium。"""
        try:
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(
                headless=self._headless,
            )
            self.context = await self.browser.new_context(
                # 不自动授权麦克风、摄像头、定位
                permissions=[],
                # 不保存登录态
                no_viewport=False,
            )
            self.page = await self.context.new_page()
            logger.info("browser_start: Chromium 已启动 (headless=%s)", self._headless)
        except Exception as exc:
            logger.error("browser_start: Chromium 启动失败: %s", exc)
            await self._cleanup()
            raise

    async def _restart(self) -> None:
        """安全关闭旧资源并重新启动。

        连续重启失败最多 3 次。
        """
        if self.restart_fail_count >= MAX_RESTART_FAIL_COUNT:
            logger.error("browser_restart: 连续失败 %d 次, 放弃重建", MAX_RESTART_FAIL_COUNT)
            raise RuntimeError("BROWSER_RESTART_FAILED")

        logger.info("browser_restart: 开始重建 (attempt=%d)", self.restart_fail_count + 1)

        # 安全关闭旧资源
        await self._cleanup()
        # 清空 ref_store
        self.ref_store.clear()

        try:
            await self._start()
            self.restart_fail_count = 0
            logger.info("browser_restart: 重建成功")
        except Exception as exc:
            self.restart_fail_count += 1
            logger.error("browser_restart: 重建失败 (%d/3): %s", self.restart_fail_count, exc)
            raise

    async def _cleanup(self) -> None:
        """安全关闭所有资源（关闭异常只记录日志，不阻塞重建）。"""
        if self.page and not self.page.is_closed():
            try:
                await self.page.close()
            except Exception as exc:
                logger.warning("browser_cleanup: page.close 失败: %s", exc)
        self.page = None

        if self.context:
            try:
                await self.context.close()
            except Exception as exc:
                logger.warning("browser_cleanup: context.close 失败: %s", exc)
        self.context = None

        if self.browser:
            try:
                await self.browser.close()
            except Exception as exc:
                logger.warning("browser_cleanup: browser.close 失败: %s", exc)
        self.browser = None

        if self.playwright:
            try:
                await self.playwright.stop()
            except Exception as exc:
                logger.warning("browser_cleanup: playwright.stop 失败: %s", exc)
        self.playwright = None

    async def close(self) -> None:
        """完全关闭浏览器会话。"""
        logger.info("browser_close: 正在关闭浏览器会话...")
        await self._cleanup()
        self.ref_store.clear()
        self.restart_fail_count = 0
        logger.info("browser_close: 已关闭")


# 全局单例
_browser_session: Optional[BrowserSession] = None


def get_browser_session() -> BrowserSession:
    """获取全局 BrowserSession 单例。"""
    global _browser_session
    if _browser_session is None:
        _browser_session = BrowserSession()
    return _browser_session


async def close_browser_session() -> None:
    """关闭全局 BrowserSession。"""
    global _browser_session
    if _browser_session:
        await _browser_session.close()
        _browser_session = None
