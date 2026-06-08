"""
websocket_client.py — LEBO CLAW / 龙虾脑 Agent WebSocket 客户端

Phase 1:
- 连接云端 WebSocket
- 注册、心跳、断线重连
- 使用 asyncio.gather 并发运行心跳和消息接收
- 指数退避重连

Phase 2:
- 新增 send_json(payload: dict) 方法
- 收到 skill_call 后路由到 Skill Registry
- AGENT_BUSY 并发保护
- SKILL_NOT_FOUND 异常闭环
- start_time_perf + EventReporter 耗时计算
"""

import asyncio
import json
import logging
import time

import websockets

from core import AgentCore

logger = logging.getLogger(__name__)


class WebSocketClient:
    """Agent WebSocket 客户端，管理连接、心跳、重连、消息路由。"""

    def __init__(self, gateway_url: str, core: AgentCore):
        self.gateway_url = gateway_url
        self.core = core
        self._ws = None
        self._running = False
        self._reconnect_delay = 1  # 初始重连延迟 (秒)
        self._max_reconnect_delay = 60

    # ── 公开 API ────────────────────────────────────────────────────

    async def send_json(self, payload: dict) -> bool:
        """向云端发送 JSON 消息。

        EventReporter 通过此方法发送 step_update / task_complete。
        """
        if not self._ws:
            logger.warning("send_json: WebSocket 未连接")
            return False
        try:
            await self._ws.send(json.dumps(payload))
            return True
        except Exception as e:
            logger.error("send_json 失败: %s", e)
            return False

    async def stop(self) -> None:
        """停止客户端。"""
        self._running = False
        if self._ws:
            await self._ws.close()

    # ── 主连接循环 ──────────────────────────────────────────────────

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

    async def _reconnect_wait(self) -> None:
        """指数退避等待后重连。"""
        logger.info("将在 %d 秒后重连...", self._reconnect_delay)
        await asyncio.sleep(self._reconnect_delay)
        self._reconnect_delay = min(
            self._reconnect_delay * 2, self._max_reconnect_delay
        )

    # ── 心跳 ────────────────────────────────────────────────────────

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

    # ── 消息接收 ────────────────────────────────────────────────────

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

                await self._route_message(msg)

        except asyncio.CancelledError:
            pass
        except websockets.ConnectionClosed:
            logger.warning("消息接收循环：连接已关闭")
        except Exception as e:
            logger.error("消息接收循环异常: %s", e)

    async def _route_message(self, msg: dict) -> None:
        """根据消息类型路由到对应处理器。"""
        msg_type = msg.get("type")

        if msg_type == "skill_call":
            await self._handle_skill_call(msg)
        elif msg_type == "cancel_task":
            task_id = msg.get("task_id", "")
            logger.info("收到 cancel_task: task=%s", task_id)
            self.core.current_task_id = None
            self.core.status = "idle"
        else:
            logger.info("收到未知消息类型: %s", msg_type)

    # ── skill_call 处理 ────────────────────────────────────────────

    async def _handle_skill_call(self, msg: dict) -> None:
        """处理 skill_call：路由、执行、回传。

        流程：
        1. 读取 task_id, skill_name, params
        2. AGENT_BUSY 检查
        3. 记录 start_time_perf
        4. 构造 EventReporter + SkillContext
        5. 查找 Skill
        6. SKILL_NOT_FOUND 异常闭环
        7. 执行 Skill
        8. finally 恢复 Agent 状态
        """
        from skills.context import SkillContext, EventReporter
        from skill_registry import get_skill

        task_id = msg.get("task_id", "unknown")
        skill_name = msg.get("skill_name", "unknown")
        params = msg.get("params", {})

        # ── AGENT_BUSY 并发保护 ──────────────────────────────────
        if self.core.status == "executing" and self.core.current_task_id is not None:
            logger.warning(
                "AGENT_BUSY: 当前正在执行 task=%s, 拒绝新 task=%s skill=%s",
                self.core.current_task_id, task_id, skill_name,
            )
            reporter = EventReporter(
                websocket_client=self,
                task_id=task_id,
                skill_name=skill_name,
                start_time_perf=time.perf_counter(),
            )
            await reporter.send_task_complete(
                status="failed",
                message="Windows Agent 正在执行其他任务，请稍后再试",
                final_observation=reporter.build_observation(
                    data={"current_task_id": self.core.current_task_id},
                    error={
                        "code": "AGENT_BUSY",
                        "detail": "Agent 当前已有任务正在执行",
                        "suggestion": "请等待当前任务完成后再发起新任务",
                    },
                ),
                total_steps=0,
            )
            return

        # ── 记录任务开始 ──────────────────────────────────────────
        self.core.current_task_id = task_id
        self.core.status = "executing"
        start_time_perf = time.perf_counter()

        # 构造 EventReporter 和 SkillContext
        reporter = EventReporter(
            websocket_client=self,
            task_id=task_id,
            skill_name=skill_name,
            start_time_perf=start_time_perf,
        )
        ctx = SkillContext(
            task_id=task_id,
            skill_name=skill_name,
            params=params,
            reporter=reporter,
            agent_core=self.core,
            start_time_perf=start_time_perf,
        )

        try:
            # ── 查找 Skill ────────────────────────────────────────
            skill = get_skill(skill_name)

            if skill is None:
                # SKILL_NOT_FOUND 异常闭环
                logger.warning("SKILL_NOT_FOUND: skill=%s task=%s", skill_name, task_id)
                error_data = {
                    "code": "SKILL_NOT_FOUND",
                    "detail": f"未知 Skill: {skill_name}",
                    "suggestion": (
                        "请检查后端 skill_dispatcher.py 是否下发了 "
                        "Phase 2 支持的 skill_name"
                    ),
                }
                await reporter.send_step_update(
                    step_index=0,
                    step_name="检查 Skill",
                    status="failed",
                    message=f"未知 Skill: {skill_name}",
                    progress={"current_step": 0, "estimated_total_steps": 0, "percentage": 0},
                )
                await reporter.send_task_complete(
                    status="failed",
                    message=f"未知 Skill: {skill_name}",
                    final_observation=reporter.build_observation(
                        data={"skill_name": skill_name},
                        error=error_data,
                    ),
                    total_steps=0,
                )
                return

            # ── 执行 Skill ────────────────────────────────────────
            logger.info(
                "执行 Skill: task=%s skill=%s params=%s",
                task_id, skill_name, params,
            )
            await skill.run(ctx)

        except Exception as exc:
            # 任何 Skill 异常都必须捕获并回传 task_complete failed
            logger.error(
                "Skill 执行异常: task=%s skill=%s error=%s",
                task_id, skill_name, exc, exc_info=True,
            )
            try:
                await reporter.send_task_complete(
                    status="failed",
                    message=f"Skill 执行异常: {exc}",
                    final_observation=reporter.build_observation(
                        data={"skill_name": skill_name},
                        error={
                            "code": "SKILL_EXECUTION_ERROR",
                            "detail": repr(exc),
                            "suggestion": "请检查 Agent 日志",
                        },
                    ),
                    total_steps=0,
                )
            except Exception:
                logger.error("发送 task_complete failed 失败", exc_info=True)

        finally:
            # 恢复 Agent 状态
            self.core.status = "idle"
            self.core.current_task_id = None
