"""
apps.py — app_open 工具

安全打开 Windows 白名单应用。
要求：
1. 仅支持白名单应用
2. 禁止执行任意用户输入命令
3. 禁止 shell=True
4. Windows 下优先使用 os.startfile()
5. 非 Windows 环境返回 failed
6. 返回 ToolResult
"""

import os
import sys

from .tool_result import ToolResult


ALLOWED_APPS = {
    "notepad": "notepad.exe",
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "mspaint": "mspaint.exe",
    "paint": "mspaint.exe",
}


def app_open(app_name: str) -> ToolResult:
    """安全打开白名单 Windows 应用。

    Args:
        app_name: 应用名称（不区分大小写）。

    Returns:
        ToolResult，status 为 success 表示已发起打开。
    """
    if not app_name:
        return ToolResult(
            status="failed",
            message="缺少应用名称",
            error={
                "code": "APP_NAME_MISSING",
                "detail": "params.app_name 为空",
                "suggestion": "请提供 app_name，例如 notepad / calc / mspaint",
            },
        )

    normalized = app_name.strip().lower()
    executable = ALLOWED_APPS.get(normalized)

    if not executable:
        return ToolResult(
            status="failed",
            message="应用不在白名单中",
            error={
                "code": "APP_NOT_ALLOWED",
                "detail": f"app_name={app_name} 未被允许",
                "suggestion": "Phase 2 仅支持 notepad、calc、mspaint",
            },
        )

    if sys.platform != "win32":
        return ToolResult(
            status="failed",
            message="当前平台不是 Windows",
            error={
                "code": "APP_OPEN_FAILED",
                "detail": f"sys.platform={sys.platform}",
                "suggestion": "请在 Windows 环境验证 app_open",
            },
        )

    try:
        # os.startfile 是 Windows 专用 API
        os.startfile(executable)  # type: ignore[attr-defined]
        return ToolResult(
            status="success",
            message=f"已发起打开应用：{normalized}",
            data={"app_name": normalized, "executable": executable},
        )
    except Exception as exc:
        return ToolResult(
            status="error",
            message="打开应用时发生异常",
            error={
                "code": "APP_OPEN_FAILED",
                "detail": repr(exc),
                "suggestion": "请检查该 Windows 应用是否可从当前用户会话启动",
            },
        )
