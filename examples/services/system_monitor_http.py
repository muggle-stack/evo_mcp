#!/usr/bin/env python3
"""
MCP System Monitor Server - Streamable HTTP 版本
提供系统监控功能（CPU、内存、磁盘、进程）

运行方式:
    pip install mcp starlette uvicorn psutil
    python system_monitor_http.py

服务端点: http://localhost:8003/mcp
"""

import contextlib
import platform
import uvicorn
from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.middleware.cors import CORSMiddleware
from mcp.server.fastmcp import FastMCP

try:
    import psutil
except ImportError:
    print("请安装 psutil: pip install psutil")
    exit(1)

# 创建 FastMCP 服务器
mcp = FastMCP(
    "system-monitor",
    stateless_http=True,
    json_response=True
)


def format_bytes(bytes_val: int) -> str:
    """格式化字节数"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_val < 1024:
            return f"{bytes_val:.2f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.2f} PB"


@mcp.tool()
def get_cpu_info() -> str:
    """获取 CPU 使用信息"""
    cpu_percent = psutil.cpu_percent(interval=0.5)
    cpu_count = psutil.cpu_count()
    cpu_count_logical = psutil.cpu_count(logical=True)
    cpu_freq = psutil.cpu_freq()

    result = f"""CPU 信息:
- 使用率: {cpu_percent}%
- 物理核心: {cpu_count}
- 逻辑核心: {cpu_count_logical}"""

    if cpu_freq:
        result += f"\n- 当前频率: {cpu_freq.current:.0f} MHz"

    return result


@mcp.tool()
def get_memory_info() -> str:
    """获取内存使用信息"""
    mem = psutil.virtual_memory()
    swap = psutil.swap_memory()

    return f"""内存信息:
- 总内存: {format_bytes(mem.total)}
- 已使用: {format_bytes(mem.used)} ({mem.percent}%)
- 可用: {format_bytes(mem.available)}
- Swap 总量: {format_bytes(swap.total)}
- Swap 已用: {format_bytes(swap.used)} ({swap.percent}%)"""


@mcp.tool()
def get_disk_info() -> str:
    """获取磁盘使用信息"""
    partitions = psutil.disk_partitions()
    result = "磁盘信息:\n"

    for p in partitions:
        try:
            usage = psutil.disk_usage(p.mountpoint)
            result += f"""
[{p.device}] 挂载于 {p.mountpoint}
  - 文件系统: {p.fstype}
  - 总容量: {format_bytes(usage.total)}
  - 已使用: {format_bytes(usage.used)} ({usage.percent}%)
  - 可用: {format_bytes(usage.free)}"""
        except PermissionError:
            continue

    return result


@mcp.tool()
def get_network_info() -> str:
    """获取网络接口信息"""
    net_io = psutil.net_io_counters()
    net_if = psutil.net_if_addrs()

    result = f"""网络 I/O 总计:
- 发送: {format_bytes(net_io.bytes_sent)}
- 接收: {format_bytes(net_io.bytes_recv)}
- 发送包: {net_io.packets_sent}
- 接收包: {net_io.packets_recv}

网络接口:"""

    for iface, addrs in net_if.items():
        for addr in addrs:
            if addr.family.name == 'AF_INET':
                result += f"\n- {iface}: {addr.address}"
                break

    return result


@mcp.tool()
def get_top_processes(limit: int = 5, sort_by: str = "memory") -> str:
    """
    获取资源占用最高的进程

    Args:
        limit: 返回的进程数量，默认 5
        sort_by: 排序方式，"memory" 或 "cpu"
    """
    processes = []
    for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
        try:
            pinfo = proc.info
            processes.append(pinfo)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    # 排序
    if sort_by == "cpu":
        processes.sort(key=lambda x: x['cpu_percent'] or 0, reverse=True)
    else:
        processes.sort(key=lambda x: x['memory_percent'] or 0, reverse=True)

    result = f"Top {limit} 进程 (按 {sort_by} 排序):\n"
    for i, p in enumerate(processes[:limit], 1):
        result += f"{i}. [{p['pid']}] {p['name']}: CPU {p['cpu_percent']:.1f}%, 内存 {p['memory_percent']:.1f}%\n"

    return result


@mcp.tool()
def get_system_overview() -> str:
    """获取系统概览信息"""
    boot_time = psutil.boot_time()
    import datetime
    boot_dt = datetime.datetime.fromtimestamp(boot_time)
    uptime = datetime.datetime.now() - boot_dt

    return f"""系统概览:
- 操作系统: {platform.system()} {platform.release()}
- 主机名: {platform.node()}
- 架构: {platform.machine()}
- Python: {platform.python_version()}
- 启动时间: {boot_dt.strftime('%Y-%m-%d %H:%M:%S')}
- 运行时长: {str(uptime).split('.')[0]}
- CPU 使用率: {psutil.cpu_percent()}%
- 内存使用率: {psutil.virtual_memory().percent}%"""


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
    print("System Monitor MCP Server (Streamable HTTP)")
    print("Endpoint: http://localhost:8003/mcp")
    print("Press Ctrl+C to stop")
    uvicorn.run(app, host="0.0.0.0", port=8003)
