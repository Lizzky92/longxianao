"""
tool_result.py — 统一 ToolResult 结构

对齐 AGENTS.md 错误模型，禁止使用简单的 ok: bool 作为唯一判断依据。
"""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class ToolResult:
    """统一工具返回值结构。

    status: "success" | "failed" | "timeout" | "error"
    message: 可直接展示给手机端
    data: 工具特有数据
    error: 结构化错误，成功时为 None
    """

    status: str
    message: str
    data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[Dict[str, str]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "message": self.message,
            "data": self.data,
            "error": self.error,
        }
