"""
browser_tools.py — Phase 3: 对外 Browser Tools API

提供以下原子工具:
- browser_open — 打开白名单 URL
- browser_snapshot — 双数据源页面结构化观察
- browser_click_ref — 基于 ref 点击元素
- browser_type_ref — 基于 ref 输入文本
- browser_press_key — 键盘按键
"""

import logging
from typing import Optional

from .browser_session import get_browser_session
from .browser_security import (
    validate_url_scheme,
    validate_domain_allowed,
    validate_key_allowed,
    validate_input_length,
    is_domain_allowed,
)
from .browser_snapshot import browser_snapshot as _do_snapshot
from ..tool_result import ToolResult

logger = logging.getLogger(__name__)


async def browser_open(url: str) -> ToolResult:
    """打开白名单 URL。

    流程:
    1. 校验 URL 协议
    2. 校验入口域名白名单
    3. ensure_started 自动启动或重建
    4. page.goto
    5. 校验最终 page.url 是否仍在白名单

    Args:
        url: 目标 URL。

    Returns:
        ToolResult: 成功包含 url / title。
    """
    # ── 参数校验 ────────────────────────────────────────────────────
    if not url:
        return ToolResult(
            status="failed",
            message="缺少 URL",
            error={
                "code": "URL_MISSING",
                "detail": "params.url 为空",
                "suggestion": "请提供 http/https URL",
            },
        )

    # 校验协议
    result = validate_url_scheme(url)
    if result:
        return result

    # 校验域名白名单
    result = validate_domain_allowed(url)
    if result:
        return result

    # ── 启动 / 检查浏览器 ──────────────────────────────────────────
    session = get_browser_session()
    try:
        await session.ensure_started()
    except Exception as exc:
        logger.error("browser_open: 浏览器启动失败: %s", exc)
        return ToolResult(
            status="failed",
            message="浏览器启动失败",
            error={
                "code": "BROWSER_LAUNCH_FAILED",
                "detail": repr(exc),
                "suggestion": "请检查 Playwright Chromium 是否正确安装",
            },
        )

    # ── 导航 ────────────────────────────────────────────────────────
    page = session.page
    assert page is not None
    try:
        logger.info("browser_open: 正在打开 url=%s", url)
        await page.goto(url, wait_until="domcontentloaded", timeout=15000)
        final_url = page.url
        logger.info("browser_open: final_url=%s", final_url)
    except Exception as exc:
        logger.error("browser_open: page.goto 失败: %s", exc)
        return ToolResult(
            status="failed",
            message="页面访问失败",
            error={
                "code": "BROWSER_GOTO_FAILED",
                "detail": repr(exc),
                "suggestion": "请检查 URL 是否正确或网络是否可达",
            },
        )

    # ── 校验最终 URL ────────────────────────────────────────────────
    if not is_domain_allowed(final_url):
        logger.warning("browser_open: 最终 URL 不在白名单: %s", final_url)
        return ToolResult(
            status="failed",
            message="最终 URL 不在白名单中",
            error={
                "code": "DOMAIN_NOT_ALLOWED",
                "detail": f"入口 URL={url}, 最终 URL={final_url}",
                "suggestion": f"Phase 3 仅支持: bilibili.com, baidu.com",
            },
        )

    # 获取页面标题
    try:
        title = await page.title()
    except Exception:
        title = ""

    return ToolResult(
        status="success",
        message=f"已打开: {final_url}",
        data={
            "url": final_url,
            "title": title,
        },
    )


async def browser_snapshot_wrapper() -> ToolResult:
    """browser_snapshot 的对外包装。

    内部实现逻辑在 browser_snapshot._do_snapshot 中。
    先校验 URL，再执行双数据源 snapshot。
    """
    session = get_browser_session()
    await session.ensure_started()
    page = session.page
    assert page is not None

    # 先校验当前 page.url 是否在白名单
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

    return await _do_snapshot()


async def browser_click_ref(ref: str, snapshot_id: str) -> ToolResult:
    """点击 ref 对应元素。

    Args:
        ref: 元素 ref（格式: bref_xxx）。
        snapshot_id: 来源 snapshot_id。

    Returns:
        ToolResult: 点击结果。
    """
    session = get_browser_session()
    await session.ensure_started()
    page = session.page
    assert page is not None

    # ── 校验当前 page.url 白名单 ──────────────────────────────────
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

    # ── 校验 ref 是否存在且未过期 ──────────────────────────────────
    store = session.ref_store
    browser_ref, error_data = store.validate_ref(ref, snapshot_id)
    if error_data:
        logger.warning("browser_click_ref: ref=%s error=%s", ref, error_data["code"])
        return ToolResult(
            status="failed",
            message=error_data["code"],
            data={"ref": ref, "snapshot_id": snapshot_id},
            error=error_data,
        )

    assert browser_ref is not None

    # ── 校验 locator 是否存在 ──────────────────────────────────────
    if browser_ref.locator is None:
        logger.warning("browser_click_ref: ref=%s 无 locator, interactable=%s", ref, browser_ref.interactable)
        return ToolResult(
            status="failed",
            message=f"ref={ref} 不可交互（无 locator）",
            error={
                "code": "REF_NOT_INTERACTABLE",
                "detail": f"ref={ref} source={browser_ref.source} interactable={browser_ref.interactable}",
                "suggestion": "请使用 browser_snapshot 获取新的可交互 ref",
            },
        )

    if not browser_ref.visible:
        return ToolResult(
            status="failed",
            message=f"ref={ref} 不可见",
            error={
                "code": "REF_NOT_INTERACTABLE",
                "detail": f"ref={ref} visible=False",
                "suggestion": "请确认元素已在页面中可见",
            },
        )

    if not browser_ref.enabled:
        return ToolResult(
            status="failed",
            message=f"ref={ref} 不可用",
            error={
                "code": "REF_NOT_INTERACTABLE",
                "detail": f"ref={ref} enabled=False",
                "suggestion": "请确认元素已启用",
            },
        )

    # ── 执行点击 ────────────────────────────────────────────────────
    try:
        logger.info("browser_click_ref: ref=%s snapshot_id=%s", ref, snapshot_id)
        await browser_ref.locator.click(timeout=5000)
        return ToolResult(
            status="success",
            message=f"已点击元素: ref={ref}",
            data={"ref": ref, "snapshot_id": snapshot_id},
        )
    except Exception as exc:
        logger.error("browser_click_ref: 点击失败: ref=%s error=%s", ref, exc)
        return ToolResult(
            status="failed",
            message="元素点击失败",
            error={
                "code": "REF_NOT_INTERACTABLE",
                "detail": repr(exc),
                "suggestion": "元素可能被遮挡或不在视口中",
            },
        )


async def browser_type_ref(ref: str, snapshot_id: str, text: str, clear: bool = True) -> ToolResult:
    """向 ref 对应元素输入文本。

    Args:
        ref: 元素 ref。
        snapshot_id: 来源 snapshot_id。
        text: 要输入的文本。
        clear: 是否先清空已有内容（默认 True）。

    Returns:
        ToolResult: 输入结果。
    """
    session = get_browser_session()
    await session.ensure_started()
    page = session.page
    assert page is not None

    # ── 校验当前 page.url 白名单 ──────────────────────────────────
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

    # ── 校验 ref ────────────────────────────────────────────────────
    store = session.ref_store
    browser_ref, error_data = store.validate_ref(ref, snapshot_id)
    if error_data:
        return ToolResult(
            status="failed",
            message=error_data["code"],
            data={"ref": ref, "snapshot_id": snapshot_id},
            error=error_data,
        )

    assert browser_ref is not None

    # ── 校验 locator 和 editable ────────────────────────────────────
    if browser_ref.locator is None:
        return ToolResult(
            status="failed",
            message=f"ref={ref} 不可交互（无 locator）",
            error={
                "code": "REF_NOT_INTERACTABLE",
                "detail": f"ref={ref} source={browser_ref.source} 无 locator",
                "suggestion": "请使用 browser_snapshot 获取新的可交互 ref",
            },
        )

    if not browser_ref.editable:
        return ToolResult(
            status="failed",
            message=f"ref={ref} 不可输入",
            error={
                "code": "REF_NOT_EDITABLE",
                "detail": f"ref={ref} editable=False",
                "suggestion": "请确认该元素是输入框",
            },
        )

    # ── 密码输入阻断 ────────────────────────────────────────────────
    if browser_ref.is_password:
        logger.warning("browser_type_ref: PASSWORD_INPUT_BLOCKED ref=%s", ref)
        return ToolResult(
            status="failed",
            message="禁止向密码字段输入",
            error={
                "code": "PASSWORD_INPUT_BLOCKED",
                "detail": f"ref={ref} is password field",
                "suggestion": "请用户手动处理登录或密码输入",
            },
        )

    # ── 文本长度校验 ────────────────────────────────────────────────
    length_result = validate_input_length(text)
    if length_result:
        return length_result

    # ── 执行输入 ────────────────────────────────────────────────────
    try:
        logger.info("browser_type_ref: ref=%s text_length=%d", ref, len(text))
        if clear:
            await browser_ref.locator.fill(text, timeout=5000)
        else:
            await browser_ref.locator.type(text, delay=50, timeout=5000)

        return ToolResult(
            status="success",
            message=f"已输入文本: {text[:50]}{'...' if len(text) > 50 else ''}",
            data={
                "ref": ref,
                "snapshot_id": snapshot_id,
                "text_length": len(text),
                "clear": clear,
            },
        )
    except Exception as exc:
        logger.error("browser_type_ref: 输入失败: ref=%s error=%s", ref, exc)
        return ToolResult(
            status="failed",
            message="输入操作失败",
            error={
                "code": "REF_NOT_EDITABLE",
                "detail": repr(exc),
                "suggestion": "元素可能无法正常输入",
            },
        )


async def browser_press_key(key: str) -> ToolResult:
    """向页面发送键盘按键。

    Args:
        key: 按键名称，必须在 ALLOWED_KEYS 白名单内。

    Returns:
        ToolResult: 按键结果。
    """
    # ── 按键白名单校验 ──────────────────────────────────────────────
    result = validate_key_allowed(key)
    if result:
        return result

    session = get_browser_session()
    await session.ensure_started()
    page = session.page
    assert page is not None

    # ── 校验当前 page.url 白名单 ──────────────────────────────────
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

    # ── 执行按键 ────────────────────────────────────────────────────
    try:
        logger.info("browser_press_key: key=%s", key)
        await page.keyboard.press(key)
        return ToolResult(
            status="success",
            message=f"已发送按键: {key}",
            data={"key": key},
        )
    except Exception as exc:
        logger.error("browser_press_key: 按键失败: key=%s error=%s", key, exc)
        return ToolResult(
            status="failed",
            message="按键操作失败",
            error={
                "code": "KEY_NOT_ALLOWED",
                "detail": repr(exc),
                "suggestion": "请检查页面是否正常显示",
            },
        )
