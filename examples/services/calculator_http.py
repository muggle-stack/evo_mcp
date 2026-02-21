#!/usr/bin/env python3
"""
MCP Calculator Server - Streamable HTTP 版本
使用 FastMCP + Starlette 实现 HTTP 传输

运行方式:
    pip install mcp starlette uvicorn
    python calculator_http.py

服务端点: http://localhost:8001/mcp
"""

import contextlib
import uvicorn
from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.middleware.cors import CORSMiddleware
from mcp.server.fastmcp import FastMCP

# 创建 FastMCP 服务器
mcp = FastMCP(
    "calculator",
    stateless_http=True,
    json_response=True
)


def parse_number(value, param_name: str) -> float:
    """解析数字参数"""
    if isinstance(value, (int, float)):
        return float(value)

    if isinstance(value, str):
        value = value.strip()
        operators = ['+', '-', '*', '/', '(', ')']
        check_value = value[1:] if value.startswith('-') else value

        for op in operators:
            if op in check_value:
                raise ValueError(
                    f"参数 '{param_name}' 不能是表达式 '{value}'，必须是纯数字"
                )

        try:
            return float(value)
        except ValueError:
            raise ValueError(f"参数 '{param_name}' = '{value}' 不是有效数字")

    raise ValueError(f"参数 '{param_name}' 类型错误")


@mcp.tool()
def add(a: float, b: float) -> str:
    """计算两个数的和 (a + b)"""
    result = a + b
    return f"{a} + {b} = {result}"


@mcp.tool()
def subtract(a: float, b: float) -> str:
    """计算两个数的差 (a - b)"""
    result = a - b
    return f"{a} - {b} = {result}"


@mcp.tool()
def multiply(a: float, b: float) -> str:
    """计算两个数的积 (a * b)"""
    result = a * b
    return f"{a} × {b} = {result}"


@mcp.tool()
def divide(a: float, b: float) -> str:
    """计算两个数的商 (a / b)"""
    if b == 0:
        return "错误：除数不能为0"
    result = a / b
    return f"{a} ÷ {b} = {result}"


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
    print("Calculator MCP Server (Streamable HTTP)")
    print("Endpoint: http://localhost:8001/mcp")
    print("Press Ctrl+C to stop")
    uvicorn.run(app, host="0.0.0.0", port=8001)
