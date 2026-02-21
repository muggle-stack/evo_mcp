#!/usr/bin/env python3
"""
MCP Time Server - Streamable HTTP 版本
提供时间查询和格式化功能

运行方式:
    pip install mcp starlette uvicorn
    python time_http.py

服务端点: http://localhost:8002/mcp
"""

import contextlib
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import uvicorn
from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.middleware.cors import CORSMiddleware
from mcp.server.fastmcp import FastMCP

# 创建 FastMCP 服务器
mcp = FastMCP(
    "time-service",
    stateless_http=True,
    json_response=True
)


@mcp.tool()
def get_current_time(timezone_name: str = "Asia/Shanghai") -> str:
    """
    获取指定时区的当前时间

    Args:
        timezone_name: 时区名称，如 "Asia/Shanghai", "UTC", "America/New_York"
    """
    try:
        tz = ZoneInfo(timezone_name)
        now = datetime.now(tz)
        return f"当前时间 ({timezone_name}): {now.strftime('%Y-%m-%d %H:%M:%S %Z')}"
    except Exception as e:
        return f"错误：无效的时区 '{timezone_name}' - {e}"


@mcp.tool()
def get_timestamp() -> str:
    """获取当前 Unix 时间戳（秒）"""
    ts = int(datetime.now(timezone.utc).timestamp())
    return f"当前 Unix 时间戳: {ts}"


@mcp.tool()
def format_time(
    timestamp: int,
    format_str: str = "%Y-%m-%d %H:%M:%S",
    timezone_name: str = "Asia/Shanghai"
) -> str:
    """
    将 Unix 时间戳格式化为可读时间

    Args:
        timestamp: Unix 时间戳（秒）
        format_str: 格式字符串，如 "%Y-%m-%d %H:%M:%S"
        timezone_name: 目标时区
    """
    try:
        tz = ZoneInfo(timezone_name)
        dt = datetime.fromtimestamp(timestamp, tz=tz)
        formatted = dt.strftime(format_str)
        return f"时间戳 {timestamp} = {formatted} ({timezone_name})"
    except Exception as e:
        return f"错误：{e}"


@mcp.tool()
def time_diff(timestamp1: int, timestamp2: int) -> str:
    """
    计算两个时间戳之间的差值

    Args:
        timestamp1: 第一个时间戳
        timestamp2: 第二个时间戳
    """
    diff = abs(timestamp2 - timestamp1)
    days = diff // 86400
    hours = (diff % 86400) // 3600
    minutes = (diff % 3600) // 60
    seconds = diff % 60

    parts = []
    if days > 0:
        parts.append(f"{days}天")
    if hours > 0:
        parts.append(f"{hours}小时")
    if minutes > 0:
        parts.append(f"{minutes}分钟")
    if seconds > 0 or not parts:
        parts.append(f"{seconds}秒")

    return f"时间差: {''.join(parts)}"


@contextlib.asynccontextmanager
async def lifespan(app: Starlette):
    async with mcp.session_manager.run():
        yield


# 创建 Starlette 应用
app = Starlette(
    routes=[Mount("/", app=mcp.streamable_http_app())],
    lifespan=lifespan,
)

# 添加 CORS 支持
app = CORSMiddleware(
    app,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id"],
)


if __name__ == "__main__":
    print("Time Service MCP Server (Streamable HTTP)")
    print("Endpoint: http://localhost:8002/mcp")
    print("Press Ctrl+C to stop")
    uvicorn.run(app, host="0.0.0.0", port=8002)
