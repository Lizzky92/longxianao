"""
system_url.py — system_open_url 工具

使用系统默认浏览器安全打开 URL。
要求：
1. 使用 Python 标准库 webbrowser.open(url)
2. 只允许 http:// 和 https://
3. 不允许 file://、javascript:、data: 等协议
4. 不允许使用 Playwright、Selenium 或浏览器自动化框架
5. 返回 ToolResult
"""

from urllib.parse import urlparse
import webbrowser

from .tool_result import ToolResult


def system_open_url(url: str) -> ToolResult:
    """使用系统默认浏览器打开指定 URL。

    Args:
        url: 要打开的 URL 字符串。

    Returns:
        ToolResult，status 为 success 表示已发起打开。
    """
    if not url:
        return ToolResult(
            status="failed",
            message="缺少 URL",
            error={
                "code": "URL_MISSING",
                "detail": "params.url 为空",
                "suggestion": "请在 skill_call.params.url 中提供 http/https URL",
            },
        )

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ToolResult(
            status="failed",
            message="URL 不合法",
            error={
                "code": "URL_INVALID",
                "detail": f"url={url}",
                "suggestion": "Phase 2 仅允许 http 或 https URL",
            },
        )

    try:
        opened = webbrowser.open(url, new=2, autoraise=True)
        if not opened:
            return ToolResult(
                status="failed",
                message="默认浏览器打开失败",
                error={
                    "code": "URL_OPEN_FAILED",
                    "detail": f"webbrowser.open 返回 False, url={url}",
                    "suggestion": "请检查 Windows 默认浏览器设置",
                },
            )

        return ToolResult(
            status="success",
            message=f"已发起打开网页：{url}",
            data={"url": url},
        )
    except Exception as exc:
        return ToolResult(
            status="error",
            message="打开网页时发生异常",
            error={
                "code": "URL_OPEN_FAILED",
                "detail": repr(exc),
                "suggestion": "请检查系统默认浏览器是否可用",
            },
        )
