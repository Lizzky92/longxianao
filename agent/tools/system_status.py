"""
system_status.py — system_status_snapshot 工具

返回系统与 Agent 轻量状态。
要求：
1. 使用标准库 platform、socket、time
2. 不要截图
3. 不要识别窗口控件
4. 不要调用 UIAutomation
5. 不要伪造 active_window_title
6. 返回 ToolResult
"""

import platform
import socket
import time

from .tool_result import ToolResult


def system_status_snapshot(agent_core) -> ToolResult:
    """获取系统与 Agent 轻量状态。

    Args:
        agent_core: AgentCore 实例，用于读取当前任务状态。

    Returns:
        ToolResult，data 中包含系统信息和 Agent 运行状态。
    """
    try:
        data = {
            "hostname": socket.gethostname(),
            "platform": platform.platform(),
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "agent_runtime_status": getattr(agent_core, "status", "unknown"),
            "status_reason": "executing_current_skill",
            "current_task_id": getattr(agent_core, "current_task_id", None),
            "timestamp": int(time.time()),
        }
        return ToolResult(
            status="success",
            message="系统状态获取成功",
            data=data,
        )
    except Exception as exc:
        return ToolResult(
            status="error",
            message="获取系统状态时发生异常",
            error={
                "code": "SYSTEM_STATUS_FAILED",
                "detail": repr(exc),
                "suggestion": "请检查标准库调用权限",
            },
        )
