"""
agent.py — LEBO CLAW / 龙虾脑 Agent 启动入口

Phase 1:
- 解析命令行参数
- 初始化 Agent Core
- 启动 WebSocket 客户端并持续运行
- 支持 --gateway 参数指定云端地址

启动示例:
    python agent.py --gateway ws://127.0.0.1:8000/ws/agent
"""

import argparse
import asyncio
import logging
import signal
import sys

from core import AgentCore
from websocket_client import WebSocketClient


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


async def main() -> None:
    parser = argparse.ArgumentParser(description="LEBO CLAW / 龙虾脑 Windows Agent")
    parser.add_argument(
        "--gateway",
        default="ws://127.0.0.1:8000/ws/agent",
        help="云端 WebSocket 地址 (默认: ws://127.0.0.1:8000/ws/agent)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="日志级别 (默认: INFO)",
    )
    args = parser.parse_args()

    setup_logging(args.log_level)
    logger = logging.getLogger("agent")

    logger.info("LEBO CLAW Agent 启动中...")
    logger.info("云端地址: %s", args.gateway)

    # 初始化 Agent Core
    core = AgentCore()
    logger.info("Agent ID: %s", core.agent_id)
    logger.info("Hostname: %s", core.hostname)
    logger.info("OS: %s", core.os_version)

    # 初始化 WebSocket 客户端
    client = WebSocketClient(args.gateway, core)

    # 注册信号处理以便优雅退出
    stop_event = asyncio.Event()

    def _signal_handler():
        logger.info("收到退出信号，正在停止...")
        stop_event.set()

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _signal_handler)
        except NotImplementedError:
            # Windows 不支持 add_signal_handler
            pass

    # 启动连接主循环（在任务中运行以便可以取消）
    connect_task = asyncio.create_task(client.connect_forever())

    # 等待退出信号
    await stop_event.wait()

    # 优雅关闭
    logger.info("正在停止 Agent...")
    await client.stop()
    connect_task.cancel()
    try:
        await connect_task
    except asyncio.CancelledError:
        pass

    logger.info("Agent 已停止")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
