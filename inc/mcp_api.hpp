/*
 * Copyright (C) 2026 SpacemiT (Hangzhou) Technology Co. Ltd.
 * SPDX-License-Identifier: Apache-2.0
 */

/**
 * MCP C++ SDK
 *
 * Model Context Protocol 客户端库
 * 支持 stdio 和 Unix Socket 两种传输方式
 *
 * 使用示例:
 *
 *   #include <mcp_api.hpp>
 *
 *   // 单服务器
 *   auto transport = mcp::createStdioTransport({"python3", {"server.py"}});
 *   mcp::MCPClient client(std::move(transport));
 *   client.connect();
 *   client.initialize();
 *   auto result = client.callTool("add", {{"a", 1}, {"b", 2}});
 *
 *   // 多服务器
 *   mcp::MCPManager manager;
 *   manager.addStdioServer("calc", {"python3", {"calc.py"}});
 *   manager.startAll();
 *   manager.callTool("add", {{"a", 1}, {"b", 2}});  // 自动路由
 */

#ifndef MCP_API_HPP
#define MCP_API_HPP

#include <string>
#include <vector>
#include <memory>
#include <functional>
#include <chrono>
#include <map>
#include <stdexcept>
#include <nlohmann/json.hpp>

namespace mcp {

using json = nlohmann::json;

// ============================================================================
// 版本信息
// ============================================================================

constexpr const char* SDK_VERSION = "1.0.0";
constexpr const char* PROTOCOL_VERSION = "2024-11-05";

// ============================================================================
// 错误码
// ============================================================================

enum class ErrorCode {
    None = 0,

    // 传输层错误 (1xx)
    TransportError = 100,
    ConnectionFailed = 101,
    ConnectionClosed = 102,
    SendFailed = 103,
    ReceiveFailed = 104,
    Timeout = 105,

    // 协议层错误 (2xx)
    ProtocolError = 200,
    InvalidResponse = 201,
    InitializeFailed = 202,

    // 服务器错误 (3xx)
    ServerError = 300,
    ToolNotFound = 301,
    ServerNotFound = 302,
    ToolCallFailed = 303,
};

/**
 * MCP 异常
 */
class MCPException : public std::runtime_error {
public:
    MCPException(ErrorCode code, const std::string& msg)
        : std::runtime_error(msg), code_(code) {}

    ErrorCode code() const { return code_; }

private:
    ErrorCode code_;
};

// ============================================================================
// Transport 抽象接口
// ============================================================================

/**
 * 传输层抽象基类
 * 定义 MCP 传输层的统一接口
 */
class Transport {
public:
    virtual ~Transport() = default;

    /**
     * 连接/启动传输
     * @return 成功返回 true
     */
    virtual bool connect() = 0;

    /**
     * 断开/关闭传输
     */
    virtual void disconnect() = 0;

    /**
     * 检查连接状态
     */
    virtual bool isConnected() const = 0;

    /**
     * 发送数据
     * @param data 要发送的数据（应以换行符结尾）
     * @return 成功返回 true
     */
    virtual bool send(const std::string& data) = 0;

    /**
     * 接收一行数据（阻塞，带超时）
     * @param timeout 超时时间
     * @return 接收到的数据（不含换行符），超时或错误返回空字符串
     */
    virtual std::string receive(std::chrono::milliseconds timeout = std::chrono::milliseconds(5000)) = 0;

    /**
     * 获取传输类型名称
     */
    virtual std::string typeName() const = 0;
};

// ============================================================================
// Transport 配置
// ============================================================================

/**
 * Stdio Transport 配置
 * 用于 fork 子进程并通过管道通信
 */
struct StdioConfig {
    std::string command;                    // 要执行的命令
    std::vector<std::string> args;          // 命令参数
    std::string workingDir;                 // 工作目录（可选）
    std::map<std::string, std::string> env;  // 额外环境变量（可选）
};

/**
 * Unix Socket Transport 配置
 * 用于连接到 Unix Domain Socket
 */
struct UnixSocketConfig {
    std::string socketPath;  // Socket 文件路径
};

/**
 * HTTP Transport 配置
 * 用于 Streamable HTTP 传输（MCP 官方推荐的网络传输方式）
 */
struct HttpConfig {
    std::string url;                            // MCP 端点 URL (如 http://host:port/mcp)
    std::map<std::string, std::string> headers;  // 额外 HTTP 头（可选）
    std::chrono::milliseconds timeout{30000};   // 请求超时
    bool enableSSE = true;                      // 是否启用 SSE 响应
};

// ============================================================================
// Transport 工厂函数
// ============================================================================

/**
 * 创建 Stdio Transport
 */
std::unique_ptr<Transport> createStdioTransport(const StdioConfig& config);

/**
 * 创建 Unix Socket Transport
 */
std::unique_ptr<Transport> createUnixSocketTransport(const UnixSocketConfig& config);

/**
 * 创建 HTTP Transport (Streamable HTTP)
 */
std::unique_ptr<Transport> createHttpTransport(const HttpConfig& config);

// ============================================================================
// 工具相关类型
// ============================================================================

/**
 * 工具定义
 */
struct Tool {
    std::string name;        // 工具名称
    std::string description;  // 工具描述
    json inputSchema;        // 输入参数 JSON Schema

    /**
     * 从 JSON 构造
     */
    static Tool fromJson(const json& j) {
        Tool tool;
        tool.name = j.value("name", "");
        tool.description = j.value("description", "");
        if (j.contains("inputSchema")) {
            tool.inputSchema = j["inputSchema"];
        }
        return tool;
    }

    /**
     * 转换为 JSON
     */
    json toJson() const {
        return {
            {"name", name},
            {"description", description},
            {"inputSchema", inputSchema}
        };
    }
};

/**
 * 工具调用结果
 */
struct ToolResult {
    bool success = true;               // 是否成功
    std::vector<std::string> contents;  // 文本内容列表
    std::string error;                 // 错误信息（如果失败）
    json rawResult;                    // 原始 JSON 结果
};

/**
 * 服务器信息
 */
struct ServerInfo {
    std::string name;       // 服务器名称
    std::string version;    // 服务器版本
    json capabilities;      // 服务器能力
};

// ============================================================================
// MCPClient - 单服务器客户端
// ============================================================================

/**
 * 客户端配置
 */
struct ClientConfig {
    std::string name = "mcp-cpp-client";    // 客户端名称
    std::string version = "1.0.0";          // 客户端版本
    std::chrono::milliseconds timeout{5000};  // 默认超时
};

/**
 * MCP 客户端
 * 负责与单个 MCP 服务器的通信
 */
class MCPClient {
public:
    /**
     * 构造函数
     * @param transport 传输层实例（所有权转移）
     * @param config 客户端配置
     */
    explicit MCPClient(std::unique_ptr<Transport> transport, const ClientConfig& config = {});

    ~MCPClient();

    // 禁止拷贝
    MCPClient(const MCPClient&) = delete;
    MCPClient& operator=(const MCPClient&) = delete;

    // 允许移动
    MCPClient(MCPClient&&) noexcept;
    MCPClient& operator=(MCPClient&&) noexcept;

    /**
     * 连接到服务器
     * @return 成功返回 true
     */
    bool connect();

    /**
     * 初始化 MCP 会话
     * 发送 initialize 请求和 notifications/initialized 通知
     * @return 成功返回 true
     */
    bool initialize();

    /**
     * 获取工具列表
     * @return 工具列表
     */
    std::vector<Tool> listTools();

    /**
     * 调用工具
     * @param name 工具名称
     * @param args 参数
     * @return 调用结果
     */
    ToolResult callTool(const std::string& name, const json& args);

    /**
     * 关闭连接
     */
    void shutdown();

    // 状态查询
    bool isConnected() const;
    bool isInitialized() const;
    const ServerInfo& serverInfo() const;
    const std::string& name() const;

private:
    class Impl;
    std::unique_ptr<Impl> impl_;
};

// ============================================================================
// MCPManager - 多服务器管理
// ============================================================================

/**
 * 服务器状态
 */
enum class ServerState {
    Disconnected,   // 未连接
    Connecting,     // 连接中
    Initializing,   // 初始化中
    Ready,          // 就绪
    Reconnecting,   // 重连中
    Error           // 错误
};

/**
 * 服务器状态信息
 */
struct ServerStatus {
    std::string name;           // 服务器名称
    ServerState state;          // 当前状态
    std::vector<Tool> tools;    // 可用工具
    std::string lastError;      // 最后错误信息
};

/**
 * MCP 管理器
 * 管理多个 MCP 服务器连接，提供工具自动路由
 */
class MCPManager {
public:
    MCPManager();
    ~MCPManager();

    // 禁止拷贝
    MCPManager(const MCPManager&) = delete;
    MCPManager& operator=(const MCPManager&) = delete;

    // ========== 服务器管理 ==========

    /**
     * 添加 Stdio 服务器
     * @param name 服务器标识名
     * @param config Stdio 配置
     */
    void addStdioServer(const std::string& name, const StdioConfig& config);

    /**
     * 添加 Unix Socket 服务器
     * @param name 服务器标识名
     * @param config Unix Socket 配置
     */
    void addUnixSocketServer(const std::string& name, const UnixSocketConfig& config);

    /**
     * 添加 HTTP 服务器 (Streamable HTTP)
     * @param name 服务器标识名
     * @param config HTTP 配置
     */
    void addHttpServer(const std::string& name, const HttpConfig& config);

    /**
     * 移除服务器
     */
    bool removeServer(const std::string& name);

    /**
     * 启动指定服务器
     */
    bool startServer(const std::string& name);

    /**
     * 停止指定服务器
     */
    void stopServer(const std::string& name);

    /**
     * 启动所有已配置的服务器
     */
    void startAll();

    /**
     * 停止所有服务器
     */
    void stopAll();

    // ========== 等待服务器 ==========

    /**
     * 等待至少一个服务器就绪
     * @param timeout 超时时间
     * @return 有服务器就绪返回 true
     */
    bool waitForAnyServer(std::chrono::milliseconds timeout = std::chrono::milliseconds(30000));

    /**
     * 等待所有服务器就绪
     */
    bool waitForAllServers(std::chrono::milliseconds timeout = std::chrono::milliseconds(60000));

    // ========== 工具操作 ==========

    /**
     * 获取所有可用工具
     */
    std::vector<Tool> getAllTools() const;

    /**
     * 获取所有工具（JSON 格式）
     */
    json getAllToolsJson() const;

    /**
     * 调用工具（自动路由到正确的服务器）
     * @param toolName 工具名称
     * @param args 参数
     * @return 调用结果
     */
    ToolResult callTool(const std::string& toolName, const json& args);

    /**
     * 查找工具所属服务器
     * @return 服务器名称，未找到返回空字符串
     */
    std::string findServerForTool(const std::string& toolName) const;

    // ========== 状态查询 ==========

    /**
     * 获取所有服务器状态
     */
    std::vector<ServerStatus> getStatuses() const;

    /**
     * 获取指定服务器状态
     */
    ServerStatus getStatus(const std::string& name) const;

    /**
     * 获取就绪服务器数量
     */
    size_t readyServerCount() const;

    /**
     * 检查是否有可用服务器
     */
    bool hasAvailableServers() const;

    // ========== 事件回调 ==========

    using ServerEventHandler = std::function<void(const std::string& serverName, ServerState state)>;
    using ToolChangeHandler = std::function<void(const std::vector<Tool>& tools)>;

    /**
     * 设置服务器状态变化回调
     */
    void onServerEvent(ServerEventHandler handler);

    /**
     * 设置工具列表变化回调
     */
    void onToolChange(ToolChangeHandler handler);

private:
    class Impl;
    std::unique_ptr<Impl> impl_;
};

// ============================================================================
// SDK 初始化
// ============================================================================

/**
 * 初始化 SDK
 * 可选调用，用于全局资源初始化
 */
void init();

/**
 * 清理 SDK 资源
 */
void cleanup();

/**
 * RAII 初始化助手
 */
struct SDKInit {
    SDKInit() { init(); }
    ~SDKInit() { cleanup(); }

    // 禁止拷贝
    SDKInit(const SDKInit&) = delete;
    SDKInit& operator=(const SDKInit&) = delete;
};

}  // namespace mcp

#endif  // MCP_API_HPP
