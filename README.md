# MCP SDK - Model Context Protocol 客户端

Model Context Protocol (MCP) C++ 客户端 SDK，支持 stdio/Unix Socket/HTTP 多传输方式、多服务器管理和自动工具路由。

## 特性

- 三种传输方式：stdio（子进程）、Unix Domain Socket、Streamable HTTP（MCP 官方推荐）
- 单服务器客户端（`MCPClient`）和多服务器管理器（`MCPManager`）
- 自动工具路由：调用工具时自动定位所属服务器
- 事件回调：服务器状态变化、工具列表更新通知
- JSON-RPC 2.0 协议实现
- 遵循 MCP 协议版本 2024-11-05

## 依赖

### 系统依赖

| 平台 | 安装命令 |
|------|---------|
| Ubuntu/Debian | `sudo apt install libcurl4-openssl-dev` |
| macOS | `brew install curl` |

nlohmann/json v3.11.3 由 CMake FetchContent 自动下载。

MCP 服务端示例需要 Python：`pip install mcp starlette uvicorn psutil flask`

## 编译

```bash
mkdir -p build && cd build
cmake .. && make -j$(nproc 2>/dev/null || sysctl -n hw.ncpu)
```

CMake 选项：

| 选项 | 默认 | 说明 |
|------|------|------|
| `MCP_BUILD_SHARED` | ON | 构建共享库 |
| `MCP_BUILD_STATIC` | ON | 构建静态库 |
| `MCP_BUILD_EXAMPLES` | ON | 构建示例程序 |

编译产物：

```
build/lib/libmcp.a       # 静态库
build/lib/libmcp.so      # 共享库（Linux）/ libmcp.dylib（macOS）
build/bin/example_simple  # 单服务器示例
build/bin/example_multi   # 多服务器示例
build/bin/llm_chat        # LLM + MCP 交互式对话
```

## 快速开始

### C++

**单服务器连接：**

```cpp
#include "mcp_api.hpp"

int main() {
    mcp::SDKInit sdk;  // RAII 初始化
    auto transport = mcp::createStdioTransport({"python3", {"calculator_server.py"}});
    mcp::MCPClient client(std::move(transport));
    client.connect();
    client.initialize();

    auto tools = client.listTools();
    auto result = client.callTool("add", {{"a", 10}, {"b", 20}});
    std::cout << result.contents[0] << std::endl;

    client.shutdown();
    return 0;
}
```

**多服务器管理：**

```cpp
#include "mcp_api.hpp"

int main() {
    mcp::SDKInit sdk;
    mcp::MCPManager manager;
    manager.addStdioServer("calc", {"python3", {"calculator_server.py"}});
    manager.addStdioServer("time", {"python3", {"time_server.py"}});
    manager.startAll();
    manager.waitForAnyServer();

    // 自动路由到正确的服务器
    auto result = manager.callTool("add", {{"a", 1}, {"b", 2}});
    return 0;
}
```

## 示例

```bash
# 单服务器示例
./build/bin/example_simple examples/services/calculator_stdio.py

# 多服务器示例
./build/bin/example_multi

# LLM + MCP 交互式对话
./build/bin/llm_chat -b ollama -m qwen2.5:7b \
    -S calc:python3:examples/services/calculator_stdio.py
./build/bin/llm_chat -c examples/config_stdio.json
```

`llm_chat` 命令行选项：

| 选项 | 说明 |
|------|------|
| `-b, --backend <name>` | LLM 后端：`ollama`（默认）或 `llama` |
| `-m, --model <name>` | 模型名称 |
| `-S, --stdio <name:cmd:args>` | 添加 stdio MCP 服务器 |
| `-U, --unix <name:path>` | 添加 Unix Socket MCP 服务器 |
| `-c, --config <file>` | JSON 配置文件 |

## 传输方式

支持三种传输协议，按需选择：

| 方式 | 适用场景 | 配置关键字段 |
|------|---------|-------------|
| **Stdio** | 本机子进程，最简单，自动管理生命周期 | `command`, `args` |
| **Unix Socket** | 本机长期运行的服务，高性能 | `path` |
| **Streamable HTTP** | 网络/跨机器通信，MCP 官方推荐 | `url` |

**Stdio** — 启动子进程通过 stdin/stdout 通信，进程随客户端退出自动回收：

```json
{
  "servers": [
    { "name": "Calculator", "type": "stdio", "command": "python3", "args": ["calculator_stdio.py"] }
  ]
}
```

**Unix Socket** — 连接已运行的本地服务（需先启动服务端监听 socket）：

```json
{
  "servers": [
    { "name": "Calculator", "type": "socket", "path": "/tmp/mcp_calculator.sock" }
  ]
}
```

**Streamable HTTP** — 通过 HTTP 连接远程或本地服务，支持 SSE 流式响应：

```json
{
  "servers": [
    { "name": "Calculator", "type": "http", "url": "http://localhost:8001/mcp" }
  ]
}
```

可在同一配置中混合使用多种传输方式，参见 `examples/config_mixed.json`。

## 配置文件格式

```json
{
  "backend": "ollama",
  "url": "http://localhost:11434",
  "model": "qwen2.5:7b",
  "timeout": 120,
  "system_prompt": "你是一个智能助手",
  "registry_url": "http://127.0.0.1:9000/mcp/services",
  "registry_poll_interval": 5,
  "servers": [
    { "name": "...", "type": "stdio|socket|http", "..." : "..." }
  ]
}
```

| 字段 | 必填 | 说明 |
|------|------|------|
| `servers` | 是 | MCP 服务器列表 |
| `backend` | 否 | LLM 后端：`ollama`（默认）或 `llama` |
| `url` | 否 | LLM API 地址 |
| `model` | 否 | 模型名称 |
| `timeout` | 否 | 请求超时（秒），默认 120 |
| `system_prompt` | 否 | 系统提示词 |
| `registry_url` | 否 | 注册中心地址，启用动态服务发现 |
| `registry_poll_interval` | 否 | 注册中心轮询间隔（秒），默认 5 |

完整示例参见 `examples/` 下的 `config_stdio.json`、`config_http.json`、`config_registry.json` 等。

## 注册中心

注册中心是一个轻量 Flask 服务，用于 MCP 服务的动态发现和管理。

**启动：**

```bash
pip install flask
python3 examples/registry_server.py  # 默认端口 9000
```

**工作机制：**

- MCP 服务启动时自动注册到注册中心
- 服务每 10 秒发送心跳，30 秒无心跳自动移除
- 客户端定期轮询获取最新服务列表，自动发现新服务、移除断开服务

**REST API：**

| 端点 | 方法 | 说明 |
|------|------|------|
| `/mcp/services` | GET | 获取所有在线服务列表 |
| `/mcp/register` | POST | 注册服务（需要 `name`、`type`、`url`） |
| `/mcp/unregister/<name>` | DELETE | 注销服务 |
| `/mcp/heartbeat/<name>` | POST | 心跳保活 |

使用注册中心时，配置文件中 `servers` 可以为空，服务列表由注册中心动态提供：

```json
{
  "registry_url": "http://127.0.0.1:9000/mcp/services",
  "registry_poll_interval": 5,
  "servers": []
}
```

## API 概览

### 核心类（命名空间 `mcp::`）

| 类 | 说明 |
|----|------|
| `MCPClient` | 单服务器 MCP 客户端 |
| `MCPManager` | 多服务器管理器，自动工具路由 |
| `Transport` | 传输层抽象基类 |
| `Tool` | MCP 工具定义（名称、描述、JSON Schema 参数） |
| `ToolResult` | 工具调用结果 |
| `SDKInit` | RAII 初始化辅助类 |

### 传输工厂函数

| 函数 | 说明 |
|------|------|
| `createStdioTransport(config)` | 创建 stdio 传输（子进程通信） |
| `createUnixSocketTransport(config)` | 创建 Unix Socket 传输 |
| `createHttpTransport(config)` | 创建 HTTP 传输（Streamable HTTP + SSE） |

### MCPClient 关键方法

| 方法 | 说明 |
|------|------|
| `connect()` / `initialize()` | 建立连接并初始化 MCP 会话 |
| `listTools()` | 获取服务器提供的工具列表 |
| `callTool(name, args)` | 调用工具并返回结果 |
| `shutdown()` | 关闭连接 |

### MCPManager 关键方法

| 方法 | 说明 |
|------|------|
| `addStdioServer()` / `addHttpServer()` | 注册 MCP 服务器 |
| `startAll()` / `stopAll()` | 启动/停止所有服务器 |
| `getAllTools()` | 聚合所有服务器的工具列表 |
| `getAllToolsJson()` | 获取 OpenAI 格式的工具定义 JSON |
| `callTool(name, args)` | 调用工具（自动路由到正确服务器） |
| `onServerEvent(handler)` | 注册服务器状态变化回调 |

## CMake 集成

```cmake
add_subdirectory(modules/mcp)
target_link_libraries(your_target PRIVATE mcp)
```

## 许可证

MIT License - 详见 [LICENSE](LICENSE)
