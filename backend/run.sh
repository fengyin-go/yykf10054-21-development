#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
# 预置环境（例如评测镜像）可能已装好依赖但没有 pip 可执行文件；
# 只有在 pip 可用时才同步 requirements，避免阻断已就绪的服务启动。
if [ -x .venv/bin/pip ]; then
  .venv/bin/pip install -q -r requirements.txt
elif .venv/bin/python -m pip --version >/dev/null 2>&1; then
  .venv/bin/python -m pip install -q -r requirements.txt
fi
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
