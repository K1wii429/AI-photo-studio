# AI 照相馆（ai-photo-studio）

面向普通消费者、摄影师及照相馆运营人员的数字化照相馆系统：拍摄/上传 → 人脸与质量检测 → 智能构图裁剪 → AI 抠图/换背景/美颜/换装/证件照生成 → 作品管理 → 订单与交付。

## 技术栈
- **前端**：Vue 3 + Vite + Element Plus（用户端 + 后台管理端）
- **后端**：Python FastAPI + SQLAlchemy（SQLite 起步）
- **AI 双引擎**（`ImageEditProvider` 接口，F39 路由选择）：
  - `DashScopeProvider`（F37）：阿里云百炼 qwen-image-edit-plus / qwen-image-2.0 / qwen3-vl-plus
  - `LocalDiffusionProvider`（F38）：diffusers + SD-Turbo / SD 1.5（离线免费模式，CPU 可跑）
- **本地图像处理**：rembg（人像抠图，出透明底）+ OpenCV（美颜/白平衡/裁剪）

## 快速开始

### 后端
> 需要 **Python 3.11+**（代码使用了 `datetime.UTC`；CI 在 3.11 上验证）

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy ..\.env.example .env                        # 填入 DASHSCOPE_API_KEY
uvicorn app.main:app --reload                    # 打开 http://127.0.0.1:8000/docs
```

### 前端
```bash
cd frontend
npm install
npm run dev
```

## 协作规范（务必阅读 docs/ 下的项目实施方案）
- 分支：`main`（保护，PR 合入）← `dev` ← `feature/F编号-描述`
- commit：`F07: 人脸质量检测接入VL模型`；一个功能编号一个 Issue + 一个 PR
- PR 至少 1 人 review；`.env`、模型权重、大图片永不入库
- **提交前自检**（CI 跑的就是这些命令，本地先过一遍就不会红叉）：
  ```bash
  cd backend && ruff check app && pytest -q   # 规则集见 backend/ruff.toml
  cd frontend && npm run build
  ```
- 每周五 dev 联调，周会记录写 `docs/meetings/`

## 功能清单
见 `docs/AI照相馆系统需求分析文档.docx`（F01–F36）与 `docs/AI照相馆-项目实施方案与分工.md`（F37–F39 + 39 项分配表）。
