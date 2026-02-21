#!/bin/bash
# 启动所有 HTTP MCP 服务器

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "启动 MCP HTTP 服务器..."
echo ""

# 检查依赖
if ! python3 -c "import mcp, starlette, uvicorn, psutil" 2>/dev/null; then
    echo "请先安装依赖: pip install mcp starlette uvicorn psutil"
    exit 1
fi

# 启动服务器
echo "[1/3] 启动 Calculator (port 8001)..."
python3 "$SCRIPT_DIR/calculator_http.py" &
PID1=$!

echo "[2/3] 启动 TimeService (port 8002)..."
python3 "$SCRIPT_DIR/time_http.py" &
PID2=$!

echo "[3/3] 启动 SystemMonitor (port 8003)..."
python3 "$SCRIPT_DIR/system_monitor_http.py" &
PID3=$!

echo ""
echo "服务器已启动:"
echo "  - Calculator:    http://localhost:8001/mcp"
echo "  - TimeService:   http://localhost:8002/mcp"
echo "  - SystemMonitor: http://localhost:8003/mcp"
echo ""
echo "现在可以运行客户端:"
echo "  cd build && ./bin/llm_chat -c ../examples/config_http.json"
echo ""
echo "按 Ctrl+C 停止所有服务器"

# 等待并清理
trap "kill $PID1 $PID2 $PID3 2>/dev/null; exit 0" INT TERM
wait
