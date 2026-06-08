"""
gateway.py — LEBO CLAW / 龙虾脑 WebSocket 网关

Phase 1:
- /ws/agent: 处理 Agent 注册、心跳、消息上报
- /ws/mobile: 向手机端广播任务状态和 Agent 状态

Phase 2:
- 状态名对齐 AGENTS.md
- step_update → RUNNING
- task_complete success → COMPLETED / failed → FAILED
"""

import json
import logging
from typing import Set

from fastapi import WebSocket, WebSocketDisconnect

from session_manager import session_manager

logger = logging.getLogger(__name__)


class AgentWebSocketHandler:
    """处理 Agent WebSocket 连接的生命周期。"""

    def __init__(self):
        self.websocket: WebSocket | None = None

    async def handle(self, ws: WebSocket) -> None:
        await ws.accept()
        self.websocket = ws
        logger.info("Agent WebSocket 已连接")

        try:
            while True:
                raw = await ws.receive_text()
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    logger.warning("Agent 发送了无效 JSON: %s", raw[:200])
                    continue

                await self._route_message(msg)

        except WebSocketDisconnect:
            logger.info("Agent WebSocket 断开连接")
        except Exception as e:
            logger.error("Agent WebSocket 异常: %s", e, exc_info=True)
        finally:
            self.websocket = None
            if session_manager.is_agent_online():
                session_manager.set_agent_offline()
                await broadcast_to_mobile({
                    "type": "agent_status",
                    "status": "offline",
                })

    async def _route_message(self, msg: dict) -> None:
        msg_type = msg.get("type")

        if msg_type == "register":
            await self._handle_register(msg)
        elif msg_type == "heartbeat":
            await self._handle_heartbeat(msg)
        elif msg_type == "step_update":
            await self._handle_step_update(msg)
        elif msg_type == "task_complete":
            await self._handle_task_complete(msg)
        elif msg_type == "task_failed":
            await self._handle_task_failed(msg)
        else:
            logger.info("Agent 发送了未知消息类型: %s", msg_type)

    async def _handle_register(self, msg: dict) -> None:
        agent_id = msg.get("agent_id", "unknown")
        agent_info = {
            "hostname": msg.get("hostname", ""),
            "os_version": msg.get("os_version", ""),
            "agent_version": msg.get("agent_version", ""),
            "capabilities": msg.get("capabilities", {}),
        }
        session_manager.set_agent_online(agent_id, agent_info)
        logger.info(
            "Agent 注册: id=%s hostname=%s os=%s version=%s",
            agent_id,
            agent_info["hostname"],
            agent_info["os_version"],
            agent_info["agent_version"],
        )
        await broadcast_to_mobile({
            "type": "agent_status",
            "status": "online",
            "agent_id": agent_id,
        })

    async def _handle_heartbeat(self, msg: dict) -> None:
        agent_id = msg.get("agent_id", "unknown")
        status = msg.get("status", "idle")
        logger.debug("心跳: agent=%s status=%s", agent_id, status)

    async def _handle_step_update(self, msg: dict) -> None:
        task_id = msg.get("task_id", "")
        step_name = msg.get("step_name", "")
        step_index = msg.get("step_index", 0)
        message = msg.get("message", "")

        logger.info(
            "step_update: task=%s step=%d name=%s msg=%s",
            task_id, step_index, step_name, message,
        )

        # Phase 2: 对齐 AGENTS.md 状态名 — RUNNING
        session_manager.update_task(
            task_id,
            "RUNNING",
            message=message,
            skill_name=msg.get("skill_name"),
        )

        # 广播给手机端
        await broadcast_to_mobile(msg)

    async def _handle_task_complete(self, msg: dict) -> None:
        task_id = msg.get("task_id", "")
        status = msg.get("status", "success")
        message = msg.get("message", "")

        logger.info("task_complete: task=%s status=%s msg=%s", task_id, status, message)

        # Phase 2: 对齐 AGENTS.md — COMPLETED / FAILED
        new_status = "COMPLETED" if status == "success" else "FAILED"
        session_manager.update_task(
            task_id,
            new_status,
            message=message,
            skill_name=msg.get("skill_name"),
        )

        # 广播给手机端
        await broadcast_to_mobile(msg)

    async def _handle_task_failed(self, msg: dict) -> None:
        task_id = msg.get("task_id", "")
        message = msg.get("message", "")

        logger.info("task_failed: task=%s msg=%s", task_id, message)

        session_manager.update_task(
            task_id,
            "FAILED",
            message=message,
            skill_name=msg.get("skill_name"),
        )

        await broadcast_to_mobile(msg)

    async def send_json(self, data: dict) -> bool:
        """向 Agent 发送 JSON 消息，失败返回 False。"""
        if not self.websocket:
            logger.warning("Agent 未连接，无法发送消息")
            return False
        try:
            await self.websocket.send_text(json.dumps(data))
            return True
        except Exception as e:
            logger.error("向 Agent 发送消息失败: %s", e)
            return False


class MobileWebSocketManager:
    """管理多个手机端 WebSocket 连接。"""

    def __init__(self):
        self.connections: Set[WebSocket] = set()

    async def add(self, ws: WebSocket) -> None:
        await ws.accept()
        self.connections.add(ws)
        logger.info("手机端已连接 (%d 个在线)", len(self.connections))

    def remove(self, ws: WebSocket) -> None:
        self.connections.discard(ws)
        logger.info("手机端已断开 (%d 个在线)", len(self.connections))

    async def broadcast(self, data: dict) -> None:
        """广播消息给所有已连接的手机端。"""
        if not self.connections:
            return
        payload = json.dumps(data)
        dead: list[WebSocket] = []
        for ws in self.connections:
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.remove(ws)


# 全局实例
agent_handler = AgentWebSocketHandler()
mobile_manager = MobileWebSocketManager()


async def broadcast_to_mobile(data: dict) -> None:
    """快捷函数：广播消息给所有手机端。"""
    await mobile_manager.broadcast(data)
