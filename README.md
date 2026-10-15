# AI 照相馆（ai-photo-studio）

面向普通消费者、摄影师及照相馆运营人员的数字化照相馆系统：拍摄/上传 → 人脸与质量检测 → 智能构图裁剪 → AI 抠图/换背景/美颜/换装/证件照生成 → 作品管理 → 订单与交付。

## 技术栈
- **前端**：Vue 3 + Vue Router + Vite，原生 Vue 玻璃质感组件（用户端 + 后台管理端）；独立 React 参考版见 `prototypes/react-reference/`
- **后端**：Python FastAPI + SQLAlchemy（SQLite 起步）
- **AI 双引擎**（`ImageEditProvider` 接口，F39 路由选择）：
  - `DashScopeProvider`（F37）：阿里云百炼 qwen-image-3.0-pro / qwen-image-2.0 / qwen3-vl-plus
  - `LocalDiffusionProvider`（F38）：diffusers + SD-Turbo / SD 1.5（离线免费模式，CPU 可跑）
- **本地图像处理**：rembg（人像抠图，出透明底）+ OpenCV（美颜/白平衡/裁剪）

## 快速开始

### 后端（需要 Python 3.11+）
> 代码使用了 `datetime.UTC`，CI 在 Python 3.11 上验证。

在项目根目录先复制配置：`cp .env.example .env`（Windows 使用 `copy`）。

macOS/Linux：
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Windows：进入 backend 后使用 `py -3.11 -m venv .venv`，再执行 `.venv\Scripts\Activate.ps1`、`pip install -r requirements.txt` 和 `uvicorn app.main:app --reload`。

接口文档：http://127.0.0.1:8000/docs 。配置读取仓库根目录 `.env`。

### 前端
```bash
cd frontend
npm install
npm run dev
```

生产前端地址 http://127.0.0.1:5173/。首页、风格、独立证件照 `/id-photo`、人像精修 `/tools`、创作、任务、编辑、作品、订单、个人中心、登录、管理员和工作人员页面均使用原生 Vue。已有接口直接联调；未提供接口的操作明确标记“功能未完成，暂时 Mock”。

三个照片上传入口均支持点击选择文件，也支持在页面上按 `Ctrl+V`（macOS 为 `⌘+V`）直接粘贴剪贴板中的图片。粘贴仍使用原有格式、大小和质量检查；在文本输入框中粘贴不会替换照片。

执行 `npm test` 检查接口请求、编辑历史、生成路线和轮播生命周期，`npm run build` 构建。隔离联调可通过 `API_PROXY_TARGET` 指定测试后端，默认仍为本机 8000。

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

## 实现状态

### 成员A（F01–F08、F22、F39）
账号注册登录与个人资料、拍摄上传与格式校验、真实本地质检、构图裁剪、模板筛选预览、双引擎任务交互已实现，数据库六表齐备。测试见 `backend/tests/test_student1.py`，验收说明见 [docs/学生1-完成与验收.md](docs/学生1-完成与验收.md)。

### 成员B（F09–F16、F21、F38）
本地图像处理（rembg 抠图 / OpenCV 美颜）与本地轻量扩散模型引擎（diffusers + SD-Turbo），进行中。

### 成员C（F17–F27、F37）
证件照、写真、头像生成与作品流程，千问 API 接入（qwen-image-3.0-pro / qwen-image-2.0 / qwen3-vl-plus），分支 `studentC`。职业照和写真已真实出图；3.0 Pro 头像、多方案及模板效果的视觉验收受每日调用预算限制，仍待完成。具体证据见 `docs/成员C-完成与验收.md`。

> 外部服务未接入时框架处于 **mock 模式**（结果图会注明），验收中需注明模拟方式。

## 功能清单
见 `docs/AI照相馆系统需求分析文档.docx`（F01–F45）、`docs/AI照相馆-项目实施方案与分工.md`（原 F01–F39 分工）及 `docs/AI照相馆-验收优化需求与系统设计.md`（教师验收后的功能、实现状态和下一阶段需求）。F40–F42 已接入，F43–F45 仍为规划。
