"""
browser_verify.py — Phase 3: 基础页面验证工具

只提供基础页面验证，不提供视频播放验证。
Phase 4 才能实现 verify_video_playing。
"""

import logging

from .browser_session import get_browser_session
from .browser_security import is_domain_allowed
from ..tool_result import ToolResult

logger = logging.getLogger(__name__)


async def verify_page_loaded() -> ToolResult:
    """验证页面是否加载完成。

    等待 document.readyState 至少为 interactive 或 complete。

    Returns:
        ToolResult: 成功返回 current_url；失败返回 BROWSER_VERIFY_FAILED。
    """
    session = get_browser_session()
    await session.ensure_started()
    page = session.page
    assert page is not None

    # 校验当前 page.url 是否在白名单
    current_url = page.url
    if not is_domain_allowed(current_url):
        return ToolResult(
            status="failed",
            message=f"当前 URL 不在白名单: {current_url}",
            error={
                "code": "DOMAIN_NOT_ALLOWED",
                "detail": f"current_url={current_url}",
                "suggestion": "请先调用 browser_open 打开白名单 URL",
            },
        )

    try:
        ready_state = await page.evaluate("document.readyState")
        if ready_state in ("interactive", "complete"):
            logger.info("browser_verify: page_loaded OK ready_state=%s url=%s", ready_state, current_url)
            return ToolResult(
                status="success",
                message=f"页面已加载: {current_url}",
                data={"url": current_url, "ready_state": ready_state},
            )
        else:
            logger.warning("browser_verify: page_loading ready_state=%s", ready_state)
            return ToolResult(
                status="success",
                message=f"页面仍在加载中: {current_url}",
                data={"url": current_url, "ready_state": ready_state},
            )
    except Exception as exc:
        logger.error("browser_verify: page_loaded 失败: %s", exc)
        return ToolResult(
            status="failed",
            message="页面加载验证失败",
            error={
                "code": "BROWSER_VERIFY_FAILED",
                "detail": repr(exc),
                "suggestion": "请检查页面是否正常打开",
            },
        )


async def verify_url_contains(text: str) -> ToolResult:
    """验证当前 URL 是否包含指定文本。

    Args:
        text: 需要在 URL 中出现的文本片段。

    Returns:
        ToolResult: 成功返回当前 URL。
    """
    session = get_browser_session()
    await session.ensure_started()
    page = session.page
    assert page is not None

    current_url = page.url
    if not is_domain_allowed(current_url):
        return ToolResult(
            status="failed",
            message=f"当前 URL 不在白名单: {current_url}",
            error={
                "code": "DOMAIN_NOT_ALLOWED",
                "detail": f"current_url={current_url}",
                "suggestion": "请先调用 browser_open 打开白名单 URL",
            },
        )

    if text in current_url:
        logger.info("browser_verify: url_contains OK text=%s url=%s", text, current_url)
        return ToolResult(
            status="success",
            message=f"URL 包含 '{text}'",
            data={"url": current_url, "matched": text},
        )
    else:
        logger.warning("browser_verify: url_contains 未匹配 text=%s url=%s", text, current_url)
        return ToolResult(
            status="failed",
            message=f"URL 不包含 '{text}'",
            data={"url": current_url, "matched": text},
            error={
                "code": "BROWSER_VERIFY_FAILED",
                "detail": f"text='{text}' 未出现在 URL '{current_url}' 中",
                "suggestion": "搜索可能未触发或页面跳转方式不同",
            },
        )


async def verify_title_exists() -> ToolResult:
    """验证页面标题是否存在且非空。

    Returns:
        ToolResult: 成功返回标题；失败返回 BROWSER_VERIFY_FAILED。
    """
    session = get_browser_session()
    await session.ensure_started()
    page = session.page
    assert page is not None

    current_url = page.url
    if not is_domain_allowed(current_url):
        return ToolResult(
            status="failed",
            message=f"当前 URL 不在白名单: {current_url}",
            error={
                "code": "DOMAIN_NOT_ALLOWED",
                "detail": f"current_url={current_url}",
                "suggestion": "请先调用 browser_open 打开白名单 URL",
            },
        )

    try:
        title = await page.title()
        if title:
            logger.info("browser_verify: title_exists OK title='%s'", title)
            return ToolResult(
                status="success",
                message=f"页面标题: {title}",
                data={"title": title, "url": current_url},
            )
        else:
            logger.warning("browser_verify: title_exists 标题为空 url=%s", current_url)
            return ToolResult(
                status="failed",
                message="页面标题为空",
                data={"title": "", "url": current_url},
                error={
                    "code": "BROWSER_VERIFY_FAILED",
                    "detail": f"page.title() 返回空字符串, url={current_url}",
                    "suggestion": "页面可能未完全加载",
                },
            )
    except Exception as exc:
        logger.error("browser_verify: title_exists 失败: %s", exc)
        return ToolResult(
            status="failed",
            message="获取页面标题失败",
            error={
                "code": "BROWSER_VERIFY_FAILED",
                "detail": repr(exc),
                "suggestion": "请检查页面是否正常打开",
            },
        )
