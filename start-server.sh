#!/bin/sh
# Linux 服务器启动脚本：Python venv + SQLite，不依赖 Docker。
# 用法：
#   ./start-server.sh                 # 默认 0.0.0.0:5000
#   TUTOR_PORT=5050 ./start-server.sh # 指定端口
set -eu

cd "$(dirname "$0")"

# .env 只放在服务器项目目录，权限 600，不提交 Git。
if [ -f .env ]; then
    set -a
    . ./.env
    set +a
fi

export TUTOR_DATA_DIR="${TUTOR_DATA_DIR:-$PWD/data}"
export TUTOR_HOST="${TUTOR_HOST:-0.0.0.0}"
export TUTOR_PORT="${TUTOR_PORT:-5000}"
export TUTOR_NO_BROWSER=1

exec .venv/bin/python launcher.py
