#!/usr/bin/env bash
# AI 照相馆 macOS / Linux 一键初始化与双端启动脚本
# 用法：
#   常规启动：./start_unix.sh
#   含本地 SD-Turbo 扩散模型：./start_unix.sh --with-diffusion
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WITH_DIFFUSION=0
if [ "${1:-}" = "--with-diffusion" ]; then
  WITH_DIFFUSION=1
fi

cd "$ROOT"
echo "=== [1/5] 检查环境配置 (.env) ==="
if [ ! -f "$ROOT/.env" ]; then
  cp "$ROOT/.env.example" "$ROOT/.env"
  echo "已从 .env.example 生成 .env。如需使用云端千问生图，请编辑 .env 填入 TOKENDANCE_API_KEY 或 DASHSCOPE_API_KEY。"
fi

echo "=== [2/5] 准备 Python 后端虚拟环境与依赖 ==="
cd "$ROOT/backend"
if [ ! -x ".venv/bin/python" ]; then
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -r requirements.txt -r requirements-imaging.txt
fi

if [ "$WITH_DIFFUSION" -eq 1 ]; then
  echo "=== [2.5/5] 安装 PyTorch / Diffusers 并准备本地 SD-Turbo 权重 ==="
  .venv/bin/pip install -r requirements-ml.txt
  .venv/bin/python -m scripts.prepare_member_b_diffusion --mirror
fi

echo "=== [3/5] 校验 478 点人脸质检模型与导入预置风格模板 ==="
.venv/bin/python -m scripts.prepare_face_quality
.venv/bin/python -m scripts.seed_member_c_templates

echo "=== [4/5] 准备前端依赖 ==="
cd "$ROOT/frontend"
if [ ! -d "node_modules" ]; then
  npm install
fi

echo "=== [5/5] 启动后端 FastAPI (8000) 与前端 Vite (5173) ==="
(cd "$ROOT/backend" && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload) &
BACK_PID=$!
trap 'kill $BACK_PID 2>/dev/null || true' EXIT
echo "前端地址: http://127.0.0.1:5173  |  后端接口文档: http://127.0.0.1:8000/docs"
cd "$ROOT/frontend" && npm run dev -- --host 127.0.0.1
