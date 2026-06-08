"""
browser_refs.py — Phase 3: BrowserRef 数据类与 ref_store 管理

定义:
- BrowserRef: 浏览器元素的 ref 数据类
- BrowserRefStore: ref 的生成、缓存、过期校验
- detect_is_password: 密码字段统一判定

依赖关系:
- 纯数据层模块，不依赖 Playwright
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class BrowserRef:
    """浏览器元素的 ref 数据类。

    由 browser_snapshot 生成，包含元素的语义信息、定位器、交互状态。
    """

    ref: str
    snapshot_id: str
    role: Optional[str]
    name: Optional[str]
    text: Optional[str]
    selector: Optional[str]
    source: str  # "accessibility" | "dom" | "merged"
    locator: Any
    visible: bool
    enabled: bool
    editable: bool
    element_type: Optional[str]
    is_password: bool
    interactable: bool  # = visible and enabled and (locator is not None)

    def to_dict(self) -> dict:
        """转换为可序列化字典（不暴露 locator 内部对象）。"""
        return {
            "ref": self.ref,
            "snapshot_id": self.snapshot_id,
            "role": self.role,
            "name": self.name,
            "text": self.text,
            "source": self.source,
            "element_type": self.element_type,
            "visible": self.visible,
            "enabled": self.enabled,
            "editable": self.editable,
            "is_password": self.is_password,
            "interactable": self.interactable,
        }


class BrowserRefStore:
    """Browser ref 存储与生命周期管理。

    每次 browser_snapshot 生成新的 snapshot_id，清空旧 ref_map。
    """

    def __init__(self):
        self.current_snapshot_id: Optional[str] = None
        self.refs: dict[str, BrowserRef] = {}
        self.snapshot_counter: int = 0

    def new_snapshot(self) -> str:
        """生成新的 snapshot_id，清空旧 ref_map。"""
        self.snapshot_counter += 1
        snapshot_id = f"bsnap-{self.snapshot_counter:04d}"
        # 清空旧的 ref_map
        self.refs.clear()
        self.current_snapshot_id = snapshot_id
        logger.info("新 snapshot_id=%s, ref_map 已清空", snapshot_id)
        return snapshot_id

    def next_ref_index(self) -> int:
        return len(self.refs) + 1

    def add_ref(self, browser_ref: BrowserRef) -> None:
        """添加 ref 到 store。"""
        self.refs[browser_ref.ref] = browser_ref

    def get_ref(self, ref: str) -> Optional[BrowserRef]:
        """获取 ref 实例。"""
        return self.refs.get(ref)

    def validate_ref(self, ref: str, snapshot_id: str) -> tuple[Optional[BrowserRef], Optional[dict]]:
        """校验 ref 是否存在且未过期。

        Returns:
            (BrowserRef, None) 校验通过
            (None, error_dict) 校验失败
        """
        browser_ref = self.refs.get(ref)
        if browser_ref is None:
            return None, {
                "code": "REF_NOT_FOUND",
                "detail": f"ref={ref} 不存在",
                "suggestion": "请先执行 browser_snapshot 获取新的 ref",
            }

        if snapshot_id != self.current_snapshot_id:
            return None, {
                "code": "REF_EXPIRED",
                "detail": (
                    f"ref={ref} belongs to snapshot_id={browser_ref.snapshot_id}, "
                    f"current_snapshot_id={self.current_snapshot_id}"
                ),
                "suggestion": "请重新执行 browser_snapshot 后再操作新的 ref",
            }

        if browser_ref.snapshot_id != snapshot_id:
            return None, {
                "code": "REF_EXPIRED",
                "detail": (
                    f"ref={ref} snapshot_id={browser_ref.snapshot_id} != "
                    f"provided snapshot_id={snapshot_id}"
                ),
                "suggestion": "请重新执行 browser_snapshot 后再操作新的 ref",
            }

        return browser_ref, None

    def clear(self) -> None:
        """清空所有状态，用于 BrowserSession 重启。"""
        self.refs.clear()
        self.current_snapshot_id = None
        self.snapshot_counter = 0
        logger.info("BrowserRefStore 已清空")


def detect_is_password(element_info: dict) -> bool:
    """统一密码字段判定函数。

    判定规则 (任一项为 true 则返回 True):
    1. input[type="password"]
    2. name / id / aria-label / placeholder 包含 password / passwd / pwd / 密码
    3. autocomplete 包含 current-password / new-password
    4. type 属性为 "password"

    Args:
        element_info: 元素信息字典，包含 tag, type, name, id, aria-label,
                      placeholder, autocomplete 等属性。

    Returns:
        bool: 是否判定为密码字段。
    """
    # 检查 type="password"
    element_type = (element_info.get("type") or "").lower()
    if element_type == "password":
        return True

    # 检查 tag + type
    tag = (element_info.get("tag") or "").lower()
    if tag == "input" and element_type == "password":
        return True

    # 在各项文本属性中搜索密码关键词
    password_keywords = ["password", "passwd", "pwd", "密码"]
    text_fields = [
        element_info.get("name") or "",
        element_info.get("id") or "",
        element_info.get("ariaLabel") or "",
        element_info.get("placeholder") or "",
        element_info.get("autocomplete") or "",
    ]

    for field in text_fields:
        field_lower = field.lower()
        for keyword in password_keywords:
            if keyword in field_lower:
                return True

    return False
