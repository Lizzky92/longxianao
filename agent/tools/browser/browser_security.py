"""
browser_security.py — Phase 3: 浏览器安全策略

URL 协议校验、域名白名单、按键白名单、输入安全约束。

依赖关系:
- 纯工具模块，不依赖其他 browser 模块
"""

import logging
from urllib.parse import urlparse

from ..tool_result import ToolResult

logger = logging.getLogger(__name__)

# ── 域名白名单 ────────────────────────────────────────────────────
# Phase 3 主目标是 B 站浏览器工具链验证
ALLOWED_DOMAINS = {
    "www.bilibili.com",
    "bilibili.com",
    "search.bilibili.com",
    "www.baidu.com",
    "baidu.com",
}

# ── 允许的按键 ─────────────────────────────────────────────────────
ALLOWED_KEYS = {
    "Enter",
    "Tab",
    "Escape",
    "Backspace",
    "ArrowUp",
    "ArrowDown",
    "ArrowLeft",
    "ArrowRight",
}

# ── 允许的 URL 协议 ────────────────────────────────────────────────
ALLOWED_SCHEMES = {"http", "https"}

# ── 文本长度限制 ───────────────────────────────────────────────────
MAX_INPUT_LENGTH = 200


def validate_url_scheme(url: str) -> ToolResult | None:
    """校验 URL 协议是否在白名单内。

    Returns:
        None 表示校验通过，ToolResult 表示校验失败。
    """
    parsed = urlparse(url)
    if parsed.scheme not in ALLOWED_SCHEMES:
        return ToolResult(
            status="failed",
            message="URL 协议不允许",
            error={
                "code": "URL_INVALID",
                "detail": f"scheme={parsed.scheme}, url={url}",
                "suggestion": f"仅允许 {', '.join(sorted(ALLOWED_SCHEMES))} 协议",
            },
        )
    if not parsed.netloc:
        return ToolResult(
            status="failed",
            message="URL 缺少域名",
            error={
                "code": "URL_INVALID",
                "detail": f"url={url}",
                "suggestion": "请提供有效的 http/https URL",
            },
        )
    return None


def is_domain_allowed(url: str) -> bool:
    """检查 URL 的域名是否在白名单中。

    支持精确匹配和子域名匹配:
    - bilibili.com 匹配 bilibili.com, www.bilibili.com, search.bilibili.com
    """
    parsed = urlparse(url)
    hostname = parsed.hostname or ""
    # 去除 www. 前缀后匹配
    for allowed in ALLOWED_DOMAINS:
        # 直接匹配
        if hostname == allowed:
            return True
        # 子域名匹配: xxx.allowed_domain
        if hostname.endswith("." + allowed):
            return True
        # 允许带 www 前缀的匹配: www.allowed_domain
        www_prefix = "www."
        if hostname.startswith(www_prefix) and hostname[len(www_prefix):] == allowed:
            return True
    return False


def validate_domain_allowed(url: str) -> ToolResult | None:
    """校验 URL 域名是否在白名单内。

    Returns:
        None 表示校验通过，ToolResult 表示校验失败。
    """
    if not is_domain_allowed(url):
        return ToolResult(
            status="failed",
            message="域名不在白名单中",
            error={
                "code": "DOMAIN_NOT_ALLOWED",
                "detail": f"url={url}",
                "suggestion": f"Phase 3 仅支持: {', '.join(sorted(ALLOWED_DOMAINS))}",
            },
        )
    return None


def validate_key_allowed(key: str) -> ToolResult | None:
    """校验按键是否在白名单内。

    Returns:
        None 表示校验通过，ToolResult 表示校验失败。
    """
    if key not in ALLOWED_KEYS:
        return ToolResult(
            status="failed",
            message="按键不在白名单中",
            error={
                "code": "KEY_NOT_ALLOWED",
                "detail": f"key={key}",
                "suggestion": f"Phase 3 仅支持: {', '.join(sorted(ALLOWED_KEYS))}",
            },
        )
    return None


def validate_input_length(text: str) -> ToolResult | None:
    """校验输入文本长度。

    Returns:
        None 表示校验通过，ToolResult 表示校验失败。
    """
    if len(text) > MAX_INPUT_LENGTH:
        return ToolResult(
            status="failed",
            message="输入文本超出长度限制",
            error={
                "code": "TEXT_TOO_LONG",
                "detail": f"length={len(text)}, max={MAX_INPUT_LENGTH}",
                "suggestion": f"最大允许 {MAX_INPUT_LENGTH} 个字符",
            },
        )
    return None
