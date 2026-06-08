"""
websocket_client.py — LEBO CLAW / 龙虾脑 Agent WebSocket 客户端

Phase 1:
- 连接云端 WebSocket
- 注册、心跳、断线重连
- 使用 asyncio.gather 并发运行心跳和消息接收
- 指数退避重连
"""

import asyncio
import json
import logging
import sys

import websockets

from core import AgentCore

logger = logging.getLogger(__name__)


class WebSocketClient:
    """Agent WebSocket 客户端，管理连接、心跳、重连。"""

    def __init__(self, gateway_url: str, core: AgentCore):
        self.gateway_url = gateway_url
        self.core = core
        self._ws = None
        self._running = False
        self._reconnect_delay = 1  # 初始重连延迟 (秒)
        self._max_reconnect_delay = 60

    async def connect_forever(self) -> None:
        """主循环：持续连接并在断开后重连。"""
        self._running = True
        while self._running:
            try:
                logger.info("正在连接云端: %s", self.gateway_url)
                async with websockets.connect(self.gateway_url) as ws:
                    self._ws = ws
                    self._reconnect_delay = 1  # 重置重连延迟
                    logger.info("WebSocket 已连接: %s", self.gateway_url)

                    # 发送注册消息
                    register_msg = self.core.build_register_message()
                    await ws.send(json.dumps(register_msg))
                    logger.info("已发送 register: agent_id=%s", self.core.agent_id)

                    # 并发运行心跳循环和消息接收循环
                    await asyncio.gather(
                        self._send_heartbeat_loop(ws),
                        self._receive_message_loop(ws),
                    )

            except websockets.ConnectionClosed:
                logger.warning("WebSocket 连接断开")
            except asyncio.CancelledError:
                logger.info("WebSocket 客户端被取消")
                break
            except Exception as e:
                logger.error("WebSocket 异常: %s", e, exc_info=True)
            finally:
                self._ws = None
                if self._running:
                    await self._reconnect_wait()

    async def _send_heartbeat_loop(self, ws) -> None:
        """后台协程：每 10 秒发送一次心跳。"""
        try:
            while self._running:
                heartbeat = self.core.build_heartbeat_message()
                await ws.send(json.dumps(heartbeat))
                logger.debug("心跳已发送: status=%s", self.core.status)
                await asyncio.sleep(10)
        except asyncio.CancelledError:
            pass
        except websockets.ConnectionClosed:
            logger.warning("心跳循环：连接已关闭")
        except Exception as e:
            logger.error("心跳循环异常: %s", e)

    async def _receive_message_loop(self, ws) -> None:
        """主循环：接收并处理 WebSocket 消息。"""
        try:
            while self._running:
                raw = await ws.recv()
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8")
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    logger.warning("收到无效 JSON: %s", raw[:200])
                    continue

                await self._route_message(msg, ws)

        except asyncio.CancelledError:
            pass
        except websockets.ConnectionClosed:
            logger.warning("消息接收循环：连接已关闭")
        except Exception as e:
            logger.error("消息接收循环异常: %s", e)

    async def _route_message(self, msg: dict, ws) -> None:
        """根据消息类型路由到对应处理器。"""
        msg_type = msg.get("type")

        if msg_type == "skill_call":
            skill_name = msg.get("skill_name", "")
            logger.info("收到 skill_call: skill=%s", skill_name)

            async def send_to_cloud(data: dict) -> None:
                await ws.send(json.dumps(data))

            await self.core.handle_skill_call(msg, send_to_cloud)

        elif msg_type == "cancel_task":
            task_id = msg.get("task_id", "")
            logger.info("收到 cancel_task: task=%s", task_id)
            self.core.current_task_id = None
            self.core.status = "idle"

        else:
            logger.info("收到未知消息类型: %s", msg_type)

    async def _reconnect_wait(self) -> None:
        """指数退避等待后重连。"""
        logger.info("将在 %d 秒后重连...", self._reconnect_delay)
        await asyncio.sleep(self._reconnect_delay)
        self._reconnect_delay = min(
            self._reconnect_delay * 2, self._max_reconnect_delay
        )

    async def stop(self) -> None:
        """停止客户端。"""
        self._running = False
        if self._ws:
            await self._ws.close()
