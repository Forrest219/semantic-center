#!/bin/bash

# BI Semantic Center 启动脚本

set -e

echo "=========================================="
echo "  BI Semantic Center 启动脚本"
echo "=========================================="

# 检查 Python 版本
if ! command -v python3 &> /dev/null; then
    echo "Error: Python3 is not installed"
    exit 1
fi

# 创建虚拟环境（如果不存在）
if [ ! -d "venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
fi

# 激活虚拟环境
source venv/bin/activate

# 安装依赖
echo "安装依赖..."
pip install -r requirements.txt

# 检查 .env 文件
if [ ! -f ".env" ]; then
    echo "复制 .env.example 到 .env..."
    cp .env.example .env
    echo "请编辑 .env 文件填入您的 API Key"
fi

# 检查 Milvus
echo "检查 Milvus..."
if ! docker info &> /dev/null; then
    echo "Warning: Docker is not running. Milvus 服务可能需要手动启动"
else
    echo "启动 Milvus..."
    docker-compose up -d milvus
    sleep 5
fi

# 启动 API
echo "启动 Semantic Center API..."
cd "$(dirname "$0")"
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

echo "=========================================="
echo "  服务已启动"
echo "  API 文档: http://localhost:8000/docs"
echo "=========================================="
