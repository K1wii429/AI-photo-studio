# AI 照相馆（ai-photo-studio）

面向普通消费者、摄影师及照相馆运营人员的数字化照相馆系统：拍摄/上传 → 人脸与质量检测 → 智能构图裁剪 → AI 抠图/换背景/美颜/换装/证件照生成 → 作品管理 → 订单与交付。

## 技术栈
- **前端**：Vue 3 + Vue Router + Vite，原生 Vue 玻璃质感组件（用户端 + 后台管理端）；独立 React 参考版见 `prototypes/react-reference/`
- **后端**：Python FastAPI + SQLAlchemy（SQLite 起步）
- **AI 双引擎**（`ImageEditProvider` 接口，F39 路由选择）：
  - `DashScopeProvider`（F37）支持 TokenDance 的 Qwen Image 2.1 Pro / Turbo，也保留阿里云百炼直连。
  - `LocalDiffusionProvider`（F38）：diffusers + SD-Turbo / SD 1.5（离线免费模式，CPU 可跑）
- **本地图像处理**：rembg（人像抠图，出透明底）+ OpenCV（美颜/白平衡/裁剪）

## 快速开始

### 后端（需要 Python 3.11+）
> 代码使用了 `datetime.UTC`，CI 在 Python 3.11 上验证。

首次安装且项目根目录尚无 `.env` 时，运行 `cp .env.example .env`（Windows 使用 `copy`）。已有配置请直接编辑，保留账户签名密钥。

#### 使用 TokenDance 千问

在根目录 `.env` 中将 `AI_DEFAULT_ROUTE` 设为 `cloud`，将 `CLOUD_PROVIDER` 设为 `tokendance`，在 `TOKENDANCE_API_KEY` 填入词元跳动密钥。图像模型 `TOKENDANCE_IMAGE_MODEL` 默认为 `qwen-image-2.1-pro`，也可选 `qwen-image-2.1-turbo`。仅后端读取密钥，修改后重启后端。切回百炼直连时使用 `CLOUD_PROVIDER=dashscope` 和独立的百炼密钥。

登录后在工作台「生成设置」中选择「TokenDance 云端」，核对模型和张数后提交。保存过本地偏好的账户会保留原选择。缺少所选服务的密钥时，工作台显示 Mock。照片质检和证件照仍在本机处理。可打开[千问样片对比](http://127.0.0.1:5173/studio?category=portrait&example=qwen)查看已生成的效果，浏览不调用模型。[接口依据与验证记录](research/tokendance.md)

#### 启动后端

macOS/Linux：
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m scripts.prepare_face_quality
uvicorn app.main:app --reload
```

Windows：进入 backend 后使用 `py -3.11 -m venv .venv`，再执行 `.venv\Scripts\Activate.ps1`、`pip install -r requirements.txt` 、`python -m scripts.prepare_face_quality` 和 `uvicorn app.main:app --reload`。

接口文档：http://127.0.0.1:8000/docs 。配置读取仓库根目录 `.env`。

质检使用本机 CPU。准备脚本下载固定版本的官方 MediaPipe 模型并校验 SHA256，默认保存到 `backend/models/face_landmarker.task`，模型不入 Git；可通过 `FACE_QUALITY_MODEL` 改路径。运行时不自动下载，模型缺失或损坏会阻止质检通过及创建生成任务。

### 前端
```bash
cd frontend
npm install
npm run dev
```

生产前端地址 http://127.0.0.1:5173/。首页、风格、创作、任务、编辑、作品、订单、个人中心、登录、管理员和工作人员页面均使用原生 Vue。已有接口直接联调；未提供接口的操作明确标记“功能未完成，暂时 Mock”（管理端 `/admin` 与工作人员中心 `/staff` 已全部接入真实接口）。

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
已集成到新版 Vue 工作台：邮箱/手机号/用户名密码登录、头像与制作偏好、相机实时引导/倒计时/确认重拍、上传校验、478点及闭眼/姿态/明显遮挡初筛、五种规格裁剪、模板分类搜索预览和任务状态/重试。既有数据库按字段增量迁移。遮挡属于启发式初筛，不提供身份认证或官方证件照合规认证。

2026-10-15 验证：后端147通过、4跳过，前端单测19通过，相机模拟浏览器3通过，生产构建通过。入口含 `test_student1.py`、`test_member1_completion.py`、`test_identity_contacts.py`；范围和证据见 [验收说明](docs/学生1-完成与验收.md)及[本轮记录](docs/verification/member1-20261015/README.md)。

### 成员B（F09–F16、F21、F38）
本地图像处理（rembg 抠图 / OpenCV 美颜）与本地轻量扩散模型引擎（diffusers + SD-Turbo），进行中。

### 成员C（F17–F27、F37）
证件照、写真、头像生成与作品流程，千问 API 接入（qwen-image-3.0-pro / qwen-image-2.0 / qwen3-vl-plus），分支 `studentC`。职业照和写真已真实出图；3.0 Pro 头像、多方案及模板效果的视觉验收受每日调用预算限制，仍待完成。具体证据见 `docs/成员C-完成与验收.md`。

### 成员D（F28–F36）
订单、支付、交付、用户权限、模板内容、售后审核、运营统计与操作审计已完成：订单状态机（待支付→已支付→制作中→已交付，含售后/退款/取消）、支付流水与异常（待确认）对账、订单历史再次下载、RBAC 三角色（user/staff/admin）、模板增删改上下架与封面上传、退款/重做/投诉工单、生成内容审核标记、统计看板与操作审计日志。管理端 `/admin` 与工作人员中心 `/staff` 已全部接入真实接口，不再使用示例数据。测试见 `backend/tests/test_student4.py`，验收说明见 [docs/成员D-完成与验收.md](docs/成员D-完成与验收.md)。

> 外部服务未接入时框架处于 **mock 模式**（结果图会注明），验收中需注明模拟方式。
> 支付同理：首期使用 `channel=mock` 的**模拟支付**，不会真实扣款；支付宝沙箱通道已预留但未配置商户参数。

## 功能清单
见 `docs/AI照相馆系统需求分析文档.docx`（F01–F36）与 `docs/AI照相馆-项目实施方案与分工.md`（F37–F39 + 39 项分配表）。
