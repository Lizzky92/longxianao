"""
browser_snapshot.py — Phase 3: 双数据源页面结构化观察

数据源 A: Playwright accessibility snapshot
数据源 B: DOM query selector 补充扫描

双数据源去重使用元素指纹，不默认修改页面 DOM。
"""

import json
import logging
from typing import Any, Optional

from playwright.async_api import Page

from .browser_refs import BrowserRef, detect_is_password
from .browser_session import get_browser_session
from ..tool_result import ToolResult

logger = logging.getLogger(__name__)

# 可交互元素 CSS 选择器
INTERACTIVE_SELECTORS = [
    "input",
    "textarea",
    "button",
    "a[href]",
    "[role='button']",
    "[role='searchbox']",
    "[role='textbox']",
    "[contenteditable='true']",
]

# B 站搜索框额外 CSS 选择器（按优先级）
BILIBILI_SEARCH_SELECTORS = [
    "input.nav-search-input",       # B 站导航栏搜索框
    "input[class*='search']",        # 通用搜索框
    "input[placeholder*='搜索']",     # placeholder 含搜索
    "input[aria-label*='搜索']",     # aria-label 含搜索
]


async def compute_element_fingerprint(element_handle) -> dict:
    """计算单个 DOM 元素的指纹。

    包含 tag、type、id、name、placeholder、ariaLabel、role、
    href、text、rect 等信息，用于去重匹配。
    """
    result = await element_handle.evaluate("""
        el => {
            const r = el.getBoundingClientRect();
            const tag = (el.tagName || '').toLowerCase();
            const text = (el.innerText || el.value || '').slice(0, 80);
            return {
                tag: tag,
                type: el.getAttribute('type') || '',
                id: el.id || '',
                name: el.getAttribute('name') || '',
                placeholder: el.getAttribute('placeholder') || '',
                ariaLabel: el.getAttribute('aria-label') || '',
                role: el.getAttribute('role') || '',
                href: el.getAttribute('href') || '',
                text: text,
                rect: {
                    x: Math.round(r.x),
                    y: Math.round(r.y),
                    width: Math.round(r.width),
                    height: Math.round(r.height)
                }
            };
        }
    """)
    return result


def fingerprint_key(fp: dict) -> str:
    """从元素指纹生成匹配 key。

    优先使用 id / name / 精确位置进行去重匹配。
    """
    rect = fp.get("rect", {})
    # key = tag + type + id + name + 位置近似
    return json.dumps({
        "tag": fp.get("tag", ""),
        "type": fp.get("type", ""),
        "id": fp.get("id", ""),
        "name": fp.get("name", ""),
        "placeholder": fp.get("placeholder", ""),
        "ariaLabel": fp.get("ariaLabel", ""),
        "role": fp.get("role", ""),
        "rect_x": rect.get("x", 0),
        "rect_y": rect.get("y", 0),
        "rect_w": rect.get("width", 0),
        "rect_h": rect.get("height", 0),
    }, sort_keys=True)


def accessibility_node_key(node: dict) -> Optional[str]:
    """为 accessibility 节点生成匹配 key。

    用于与 DOM 元素指纹进行去重匹配。
    """
    rect = node.get("bounding_box") or {}
    if not rect:
        return None
    # 使用 role + name + 位置作为匹配 key
    return json.dumps({
        "tag": _role_to_tag(node.get("role", "")),
        "type": "",
        "id": "",
        "name": node.get("name", ""),
        "placeholder": "",
        "ariaLabel": node.get("name", ""),
        "role": node.get("role", ""),
        "rect_x": rect.get("x", 0),
        "rect_y": rect.get("y", 0),
        "rect_w": rect.get("width", 0),
        "rect_h": rect.get("height", 0),
    }, sort_keys=True)


def _role_to_tag(role: str) -> str:
    """将 accessibility role 映射到对应 HTML tag。"""
    mapping = {
        "searchbox": "input",
        "textbox": "input",
        "button": "button",
        "link": "a",
        "combobox": "input",
        "menuitem": "button",
        "checkbox": "input",
        "radio": "input",
    }
    return mapping.get(role, role)


def _acc_role_to_html_tag(role: str) -> str:
    """将 accessibility role 映射到 tag 字符串用于日志/调试。"""
    return _role_to_tag(role)


def _collect_acc_nodes(node: dict, collected: list) -> None:
    """递归收集 accessibility tree 中所有节点（扁平化）。"""
    collected.append(node)
    for child in node.get("children", []):
        _collect_acc_nodes(child, collected)


def _is_interactive_acc_node(node: dict) -> bool:
    """判断 accessibility 节点是否为可交互节点。"""
    interactive_roles = {
        "searchbox", "textbox", "button", "link", "combobox",
        "menuitem", "checkbox", "radio", "slider", "tab", "switch",
    }
    role = (node.get("role") or "").lower()
    return role in interactive_roles


def _get_selector_for_dom_element(fp: dict) -> str:
    """根据元素指纹生成一个简单的 CSS 选择器。"""
    tag = fp.get("tag", "")
    element_id = fp.get("id", "")
    name_attr = fp.get("name", "")

    if element_id:
        return f"#{element_id}"
    if name_attr and tag:
        return f"{tag}[name='{name_attr}']"
    return tag or ""


async def browser_snapshot() -> ToolResult:
    """执行 browser_snapshot：双数据源提取页面元素，生成 ref_map。

    流程:
    1. 健康检查
    2. 校验当前 URL 是否在白名单
    3. 生成新 snapshot_id
    4. 读取 accessibility tree (数据源 A)
    5. DOM query 补充扫描 (数据源 B)
    6. 元素指纹去重合并
    7. 生成 ref_map
    8. 返回 snapshot 摘要

    Returns:
        ToolResult.data:
            url: 当前页面 URL
            title: 页面标题
            snapshot_id: 新生成的 snapshot_id
            ref_count: ref 总数
            refs_preview: ref 摘要列表（不暴露 locator）
    """
    from .browser_session import get_browser_session
    from .browser_security import is_domain_allowed

    session = get_browser_session()
    await session.ensure_started()
    page = session.page
    assert page is not None

    # ── 校验当前 URL 是否在白名单 ──────────────────────────────────
    current_url = page.url
    if not is_domain_allowed(current_url):
        logger.warning("browser_snapshot: DOMAIN_NOT_ALLOWED url=%s", current_url)
        return ToolResult(
            status="failed",
            message=f"当前 URL 不在白名单: {current_url}",
            error={
                "code": "DOMAIN_NOT_ALLOWED",
                "detail": f"current_url={current_url}",
                "suggestion": "请先调用 browser_open 打开白名单 URL",
            },
        )

    # ── 生成新 snapshot_id ─────────────────────────────────────────
    store = session.ref_store
    snapshot_id = store.new_snapshot()
    logger.info("browser_snapshot: snapshot_id=%s page_url=%s", snapshot_id, current_url)

    # ── 数据源 A: accessibility tree ───────────────────────────────
    acc_tree = None
    try:
        acc_tree = await page.accessibility.snapshot()
    except Exception as exc:
        logger.warning("browser_snapshot: accessibility snapshot 失败: %s", exc)
    logger.info("browser_snapshot: accessibility tree %s", "获取成功" if acc_tree else "获取失败或为空")

    # ── 数据源 B: DOM query ────────────────────────────────────────
    all_selectors = INTERACTIVE_SELECTORS + BILIBILI_SEARCH_SELECTORS
    dom_elements = []
    for selector in all_selectors:
        try:
            handles = await page.query_selector_all(selector)
            for h in handles:
                dom_elements.append((selector, h))
        except Exception as exc:
            logger.debug("browser_snapshot: selector='%s' query 失败: %s", selector, exc)

    logger.info("browser_snapshot: DOM query 发现 %d 个候选元素", len(dom_elements))

    # ── 计算 DOM 元素指纹 ──────────────────────────────────────────
    dom_fingerprints: dict[str, dict] = {}
    dom_handle_map: dict[str, Any] = {}

    for selector, handle in dom_elements:
        try:
            fp = await compute_element_fingerprint(handle)
            key = fingerprint_key(fp)
            if key not in dom_fingerprints:
                dom_fingerprints[key] = fp
                dom_handle_map[key] = handle
        except Exception as exc:
            logger.debug("browser_snapshot: DOM 指纹计算失败: %s", exc)

    # ── 处理 accessibility 节点 ────────────────────────────────────
    acc_nodes: list[dict] = []
    if acc_tree:
        _collect_acc_nodes(acc_tree, acc_nodes)
        acc_nodes = [n for n in acc_nodes if _is_interactive_acc_node(n)]
    logger.info("browser_snapshot: 发现 %d 个可交互 accessibility 节点", len(acc_nodes))

    # ── 去重合并：优先使用匹配 key ─────────────────────────────────
    processed_dom_keys: set = set()
    merged_refs: list[BrowserRef] = []

    # 第一遍: 尝试将 accessibility 节点与 DOM 元素匹配 (merged)
    for acc_node in acc_nodes:
        acc_key = accessibility_node_key(acc_node)
        if acc_key is None:
            continue

        matched_dom_key = None
        # 查找匹配的 DOM 指纹
        if acc_key in dom_fingerprints:
            matched_dom_key = acc_key
        else:
            # 如果精确匹配失败，尝试宽松匹配: 只匹配 role + 近似位置
            # 使用 role + name + 位置 (忽略 id/placeholder 等)
            acc_role = acc_node.get("role", "")
            acc_name = acc_node.get("name", "")
            acc_rect = acc_node.get("bounding_box") or {}
            for dom_key, fp in dom_fingerprints.items():
                dom_tag = _acc_role_to_html_tag(acc_role)
                if fp.get("tag") == dom_tag:
                    # 检查位置是否接近
                    dr = fp.get("rect", {})
                    dx = abs(dr.get("x", 0) - acc_rect.get("x", 0))
                    dy = abs(dr.get("y", 0) - acc_rect.get("y", 0))
                    if dx < 5 and dy < 5:
                        matched_dom_key = dom_key
                        break

        if matched_dom_key and matched_dom_key not in processed_dom_keys:
            processed_dom_keys.add(matched_dom_key)
            fp = dom_fingerprints[matched_dom_key]
            handle = dom_handle_map[matched_dom_key]
            element_type = fp.get("tag", None)
            ref = _build_ref_from_merged(
                store=store,
                snapshot_id=snapshot_id,
                acc_node=acc_node,
                fp=fp,
                handle=handle,
            )
            merged_refs.append(ref)
            logger.debug(
                "browser_ref_created ref=%s role=%s name=%s source=merged",
                ref.ref, ref.role, ref.name,
            )

    # 第二遍: 处理未被匹配的 DOM 元素 (dom-only)
    for dom_key, fp in dom_fingerprints.items():
        if dom_key in processed_dom_keys:
            continue
        handle = dom_handle_map[dom_key]
        element_type = fp.get("tag", None)
        ref = _build_ref_from_dom(
            store=store,
            snapshot_id=snapshot_id,
            fp=fp,
            handle=handle,
        )
        merged_refs.append(ref)
        logger.debug(
            "browser_ref_created ref=%s role=%s name=%s source=dom",
            ref.ref, ref.role, ref.name,
        )

    # 第三遍: 处理未被匹配的 accessibility 节点 (acc-only)
    processed_acc_by_key = set()
    for acc_node in acc_nodes:
        acc_key = accessibility_node_key(acc_node)
        if acc_key is None:
            continue
        # 检查是否已经通过 merged 处理
        acc_rect = acc_node.get("bounding_box") or {}
        already_processed = False
        for bref in merged_refs:
            if bref.role == acc_node.get("role", "") and bref.name == acc_node.get("name", ""):
                already_processed = True
                break
        if already_processed or acc_key in processed_acc_by_key:
            continue

        # accessibility-only ref (无 locator, interactable=False)
        processed_acc_by_key.add(acc_key)
        element_type = _role_to_tag(acc_node.get("role", ""))
        ref = BrowserRef(
            ref=f"bref_{store.next_ref_index():03d}",
            snapshot_id=snapshot_id,
            role=acc_node.get("role", None),
            name=acc_node.get("name", None),
            text=acc_node.get("value", None) or acc_node.get("description", None),
            selector=None,
            source="accessibility",
            locator=None,
            visible=True,
            enabled=not acc_node.get("disabled", False),
            editable=True,
            element_type=element_type or None,
            is_password=False,
            interactable=False,  # 无 locator，不可交互
        )
        store.add_ref(ref)
        merged_refs.append(ref)
        logger.debug(
            "browser_ref_created ref=%s role=%s name=%s source=accessibility interactable=false",
            ref.ref, ref.role, ref.name,
        )

    logger.info(
        "browser_snapshot snapshot_id=%s ref_count=%d (merged=%d)",
        snapshot_id, len(merged_refs), len(processed_dom_keys),
    )

    # ── 构建返回数据 ───────────────────────────────────────────────
    try:
        page_title = await page.title()
    except Exception:
        page_title = ""

    refs_preview = [r.to_dict() for r in merged_refs]

    return ToolResult(
        status="success",
        message=f"页面快照已获取，共 {len(merged_refs)} 个可交互元素",
        data={
            "url": current_url,
            "title": page_title,
            "snapshot_id": snapshot_id,
            "ref_count": len(merged_refs),
            "refs_preview": refs_preview,
        },
    )


def _build_ref_from_merged(
    store, snapshot_id: str, acc_node: dict, fp: dict, handle
) -> BrowserRef:
    """从 accessibility + DOM 合并构建 BrowserRef。"""
    element_type = fp.get("tag", None)
    is_password = detect_is_password(fp)
    visible = fp.get("rect", {}).get("width", 0) > 0 and fp.get("rect", {}).get("height", 0) > 0
    editable = fp.get("tag") in ("input", "textarea") or fp.get("role") in ("searchbox", "textbox")

    ref_index = store.next_ref_index()
    ref_id = f"bref_{ref_index:03d}"

    locator = handle  # 保存 handle 作为 locator

    browser_ref = BrowserRef(
        ref=ref_id,
        snapshot_id=snapshot_id,
        role=acc_node.get("role", None) or fp.get("role", None) or None,
        name=acc_node.get("name", None) or fp.get("ariaLabel", None) or None,
        text=acc_node.get("value", None) or acc_node.get("description", None) or fp.get("text", None) or None,
        selector=_get_selector_for_dom_element(fp) or None,
        source="merged",
        locator=locator,
        visible=visible,
        enabled=True,
        editable=editable,
        element_type=element_type,
        is_password=is_password,
        interactable=visible and True and locator is not None,
    )
    store.add_ref(browser_ref)
    return browser_ref


def _build_ref_from_dom(store, snapshot_id: str, fp: dict, handle) -> BrowserRef:
    """仅从 DOM 元素构建 BrowserRef。"""
    element_type = fp.get("tag", None)
    is_password = detect_is_password(fp)
    visible = fp.get("rect", {}).get("width", 0) > 0 and fp.get("rect", {}).get("height", 0) > 0
    editable = fp.get("tag") in ("input", "textarea") or fp.get("role") in ("searchbox", "textbox")

    ref_index = store.next_ref_index()
    ref_id = f"bref_{ref_index:03d}"

    name = fp.get("ariaLabel", None) or fp.get("name", None) or fp.get("placeholder", None)
    text = fp.get("text", None)

    browser_ref = BrowserRef(
        ref=ref_id,
        snapshot_id=snapshot_id,
        role=fp.get("role", None) or element_type,
        name=name,
        text=text,
        selector=_get_selector_for_dom_element(fp) or None,
        source="dom",
        locator=handle,
        visible=visible,
        enabled=True,
        editable=editable,
        element_type=element_type,
        is_password=is_password,
        interactable=visible and True and handle is not None,
    )
    store.add_ref(browser_ref)
    return browser_ref
