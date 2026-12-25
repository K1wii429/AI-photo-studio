# AI 照相馆 Windows 一键初始化与双端启动脚本
# 用法：
#   常规启动（含本地算法 + 抠图换底 + 模板导入）：powershell -ExecutionPolicy Bypass -File .\start_windows.ps1
#   同时安装并下载本地 SD-Turbo 扩散模型（约 5GB）：powershell -ExecutionPolicy Bypass -File .\start_windows.ps1 -WithLocalDiffusion
param(
    [switch]$WithLocalDiffusion
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Root

Write-Host "=== [1/5] 检查环境配置 (.env) ===" -ForegroundColor Cyan
if (-not (Test-Path -LiteralPath "$Root\.env")) {
    Copy-Item -LiteralPath "$Root\.env.example" -Destination "$Root\.env"
    Write-Host "已从 .env.example 生成 .env。如需使用云端千问生图，请编辑 .env 填入 TOKENDANCE_API_KEY 或 DASHSCOPE_API_KEY。" -ForegroundColor Yellow
}

Write-Host "=== [2/5] 准备 Python 后端虚拟环境与依赖 ===" -ForegroundColor Cyan
$VenvPy = "$Root\backend\.venv\Scripts\python.exe"
Set-Location -LiteralPath "$Root\backend"
if (-not (Test-Path -LiteralPath $VenvPy)) {
    python -m venv .venv
    & $VenvPy -m pip install --upgrade pip
    & $VenvPy -m pip install -r requirements.txt -r requirements-imaging.txt
}

if ($WithLocalDiffusion) {
    Write-Host "=== [2.5/5] 安装 PyTorch / Diffusers 并准备本地 SD-Turbo 权重 ===" -ForegroundColor Cyan
    & $VenvPy -m pip install -r requirements-ml.txt
    & $VenvPy -m scripts.prepare_member_b_diffusion --mirror
}

Write-Host "=== [3/5] 校验 478 点人脸质检模型与导入预置风格模板 ===" -ForegroundColor Cyan
& $VenvPy -m scripts.prepare_face_quality
& $VenvPy -m scripts.seed_member_c_templates

Write-Host "=== [4/5] 准备前端依赖 (Node.js + Vite) ===" -ForegroundColor Cyan
Set-Location -LiteralPath "$Root\frontend"
if (-not (Test-Path -LiteralPath "$Root\frontend\node_modules")) {
    npm install
}

Write-Host "=== [5/5] 启动后端 FastAPI (8000) 与前端 Vite (5173) ===" -ForegroundColor Cyan
Start-Process powershell -WorkingDirectory "$Root\backend" -ArgumentList "-NoExit", "-Command", "& '$VenvPy' -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
Start-Process powershell -WorkingDirectory "$Root\frontend" -ArgumentList "-NoExit", "-Command", "npm run dev -- --host 127.0.0.1"

Write-Host ""
Write-Host "启动完成：" -ForegroundColor Green
Write-Host "  前端工作台地址: http://127.0.0.1:5173" -ForegroundColor Yellow
Write-Host "  后端接口文档页: http://127.0.0.1:8000/docs" -ForegroundColor Yellow
