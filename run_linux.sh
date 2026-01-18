#!/bin/bash

# 进入 backend 目录
cd "$(dirname "$0")/backend" || exit

echo "Starting Dog Monitor System..."

# 检查 Python 环境
if ! command -v python &> /dev/null; then
    echo "Error: 'python' command not found. Please ensure Python is installed."
    # 尝试 python3
    if command -v python3 &> /dev/null; then
        PYTHON_CMD=python3
    else
        exit 1
    fi
else
    PYTHON_CMD=python
fi

# 启动监控引擎
echo "Starting Monitor Engine..."
nohup $PYTHON_CMD monitor.py > monitor.log 2>&1 &
MONITOR_PID=$!
echo "Monitor Engine started (PID: $MONITOR_PID)"

# 启动 Web 服务
echo "Starting Web Server..."
nohup $PYTHON_CMD server.py > server.log 2>&1 &
SERVER_PID=$!
echo "Web Server started (PID: $SERVER_PID)"

# 保存 PID 以便停止
echo $MONITOR_PID > .monitor.pid
echo $SERVER_PID > .server.pid

echo "---------------------------------------"
echo "System started successfully!"
echo "Web Interface: http://localhost:8002"
echo "Logs are in backend/monitor.log and backend/server.log"
echo "To stop: ./stop_linux.sh"
echo "---------------------------------------"
