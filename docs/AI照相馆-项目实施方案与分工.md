# AI 照相馆 · 项目实施方案与四人分工

> 基准文档：《AI照相馆系统需求分析文档》（F01–F36，P0/P1/P2 优先级）、《AI照相馆项目四人功能分工任务表》（F01–F39，A/B/C 各 10 项、D 9 项，首期 27 + 扩展 12）。
> 技术决策：《AI照相馆-技术方案.md》第十二节——**千问 API 云端主力 + 本地扩散模型备选的双引擎架构**，与分工表 F37/F38/F39 一一对应。

---

## 一、总体技术方案

### 1.1 系统架构（对应需求文档四端：用户端 / AI影像处理端 / 订单服务端 / 后台管理端）

```
┌────────────────────────────────────────────────────────┐
│ 前端 Vue3 + Element Plus（用户端 + 后台管理端）           │
│ 拍摄/上传 → 质检反馈 → 模板选择 → 任务进度 → 作品/订单    │← A 主开发，D 出管理端
└──────────────────────┬─────────────────────────────────┘
                       │ REST (JSON / multipart)
┌──────────────────────▼─────────────────────────────────┐
│ 后端 FastAPI（单服务，六大模块）                          │
│  auth │ photos │ ai │ works │ orders │ admin            │
│                                                        │
│  ★ 任务编排器（F39 路线选择+状态机）—— A 负责            │
│     统一任务表：pending→running→done/failed，进度轮询    │
│                                                        │
│  ★ ImageEditProvider 抽象接口（双引擎）                  │
│   ├─ DashScopeProvider（F37）── C 负责                  │
│   │    qwen-image-3.0-pro（编辑/换装/换背景/换脸参考）  │
│   │    qwen-image-2.0（文生图模板） qwen3-vl-plus（质检） │
│   └─ LocalDiffusionProvider（F38）B 负责               │
│        SD-Turbo / SD 1.5（diffusers 现成权重）           │
│        文生图/图生图/局部重绘，CPU 可跑（离线免费模式）   │
│                                                        │
│  本地图像处理（rembg 抠图 + OpenCV：美颜/白平衡/裁剪）    │
│                                                        │
│  数据库（SQLite 起步 → MySQL）：                         │
│  users / photos / tasks / works / orders / templates    │
│  ── D 负责                                              │
│  支付：模拟支付起步 → 支付宝沙箱（需求允许注明模拟方式）   │
└────────────────────────────────────────────────────────┘
```

### 1.2 功能编号 → 技术落点 → 负责人（39 项全覆盖）

| 成员 | 功能（优先级） | 技术落点 |
|---|---|---|
| **成员 A** | F01–F02 注册登录/资料（首期） | JWT 认证、用户表、个人资料接口 |
| | F03–F05 拍摄引导/上传/摄像头（首期） | Vue 前端 getUserMedia 拍摄组件、上传校验（格式/大小/尺寸） |
| | F06–F07 人脸检测/质量检测（首期） | 调 qwen3-vl-plus（或本地 OpenCV 预筛）输出不合格原因 |
| | F08、F22 智能裁剪/模板选择（首期） | 按证件规格裁剪逻辑 + 模板列表接口/页面 |
| | **F39 路线选择与任务状态（首期）** | 任务编排器 + Provider 路由 + 统一进度/错误展示 |
| **成员 B** | F09 智能抠图（首期） | **rembg**（U2-Net，CPU 2-5 秒/张）输出透明底前景 |
| | F10 背景替换（首期） | 双路线：本地合成（rembg 前景 + OpenCV 色彩协调）/ 云端整图改背景，由 F39 路由 |
| | F11、F13 美颜/肤色光照（首期） | OpenCV 本地处理（磨皮/白平衡/亮度），强度参数可调 |
| | F12、F14–F16 五官/发丝/服装/姿态（扩展） | 调用 DashScopeProvider（C 提供）指令编辑 + 失败重试 |
| | F21 风格迁移（扩展） | 云端指令编辑，保持身份特征 |
| | **F38 预训练扩散模型集成（首期）** | **SD-Turbo / SD 1.5**（diffusers 现成权重，CPU 可跑）→ LocalDiffusionProvider |
| **成员 C** | F17 证件照生成（首期） | 规格表（1寸25×35mm/2寸35×49mm 等）+ 底色替换 + 排版 |
| | F18–F20 职业照/写真/头像（扩展） | 模板 + qwen-image-3.0-pro 场景生成，多方案输出 |
| | F23–F24 参数调整/前后对比（首期） | 前端滑杆（亮度/对比度/美颜强度）+ 对比视图 + 撤销栈 |
| | F25 多方案生成（首期） | 一次任务并行 n 个参数/模板 → 方案列表 |
| | F26–F27 相册/下载/分享（首期） | 作品 CRUD + 高清下载 + 社交分享图（带水印） |
| | **F37 Qwen-Image API 接入（首期）** | DashScopeProvider：封装编辑/生图/重试/原图上云授权 |
| **成员 D** | F28 订单管理（首期） | 订单表 + 状态机（待支付/已支付/制作中/已交付/售后） |
| | F29 在线支付（首期） | 模拟支付起步；预留支付宝沙箱接口 |
| | F30 电子交付（首期） | 支付回调 → 交付高清件 + 订单历史再下载 |
| | F31 用户与权限（首期） | RBAC 三角色：用户/工作人员/管理员 |
| | F32 模板与内容管理（首期） | 管理端页面上架/下架模板与背景素材 |
| | F33–F34 售后/内容审核（扩展） | 退款重做流程 + 生成内容审核标记 |
| | F35–F36 运营统计/日志监控（扩展） | 统计看板 + 操作审计日志 |

### 1.3 核心数据流（对应需求文档第 5 节业务流程）

```
上传/拍摄 → [F04 校验] → [F06/F07 质检] 不合格→原因提示重拍
   ↓合格
选类型/模板 → [F39 提交任务: {photo_id, route: cloud|local, 模板, 参数}]
   ↓
Provider 执行（云端 qwen-image-edit / 本地轻量扩散模型）→ 任务状态轮询（进度条）
   ↓
[F25 多方案] → 用户预览/[F23 参数微调]/[F24 对比]
   ↓确认
[F26 保存作品] → [F27 下载/分享] 或 [F28 下单] → [F29 支付] → [F30 交付]
```

### 1.4 非功能需求落地方式

| 需求 | 落地 |
|---|---|
| 性能 | AI 任务全异步 + 任务进度轮询（F39），前端骨架屏 |
| 可靠性 | 任务状态机可重试；上传断点校验；失败原因落库 |
| 安全 | JWT + RBAC；API Key 只存服务端 `.env`（不入 Git） |
| 隐私 | 原图上云前勾选授权开关（F37 内置）；作品删除→原图按策略清理 |
| 兼容 | 响应式布局；getUserMedia 摄像头适配降级为仅上传 |
| 可扩展 | Provider 接口化：新增引擎=新增一个实现类；模板/素材数据驱动 |

### 1.5 接口契约（协作关键，第 1 周冻结 v1）

```
POST /api/auth/register|login            → A
GET/PUT /api/users/me                    → A
POST /api/photos/upload                  → A（返回 photo_id）
POST /api/ai/check       {photo_id}      → A（质检结果+原因）
GET  /api/templates?type=                → D（数据）A（页面）
POST /api/tasks {photo_id, route, template_id, params} → A（编排）
GET  /api/tasks/{task_id} {status, progress, results[]} → A
Provider.generate(image, instruction, params) -> [url] → B/C 各自实现
POST /api/works   GET /api/works?user=   → C+D（作品落库）
POST /api/orders  POST /api/orders/{id}/pay → D
```

---

## 二、GitHub 仓库协作方案

### 2.1 仓库结构（monorepo）

```
ai-photo-studio/
├── README.md              # 项目简介+快速开始
├── .gitignore             # Python/Node/IDE/.env
├── .env.example           # 配置模板（真实 .env 永不入库）
├── docs/                  # 需求文档、本方案、接口契约、周会记录
├── backend/               # FastAPI
│   ├── app/
│   │   ├── api/           # 路由：auth photos ai works orders admin
│   │   ├── core/          # 配置、安全、依赖注入
│   │   ├── models/        # ORM 六表
│   │   ├── services/      # 业务逻辑（质检、裁剪、编排）
│   │   └── providers/     # base.py + dashscope.py + local_diffusion.py
│   ├── requirements.txt
│   └── tests/
├── frontend/              # Vue3 + Vite + Element Plus
│   └── src/{views,components,api,stores}
└── .github/workflows/ci.yml   # ruff + pytest + npm build
```

### 2.2 分支与合并规则

- `main`：受保护，只接受 PR 合入，始终可运行（组长设分支保护）
- `dev`：集成分支，每个功能完成后 PR 进 dev，每周五联调一次
- `feature/F07-face-quality`：**一个功能编号一个分支**，做完即提 PR
- PR 规则：描述带功能编号+完成标准勾选；**至少 1 人 review 后合并**；冲突自己 rebase
- commit 格式：`F07: 人脸质量检测接入VL模型`；禁止 `update` `修改` 这类无信息提交
- 每个 F 编号在 GitHub 建 Issue，PR 里写 `Closes #编号`，看板看进度
- `.env`、模型权重、大图片**永不入库**；docx 文档统一放 `docs/`

### 2.3 每周节奏

| 时点 | 动作 |
|---|---|
| 周一 | 站会 15min：对齐本周 Issue，认领任务 |
| 每天 | push 小步提交，PR 随写随提 |
| 周五 | dev 联调 + 周会记录进 `docs/meetings/`，演示可运行版本 |

---

## 三、开发里程碑（建议 6 周）

| 周 | 目标 | 覆盖 |
|---|---|---|
| W1 | 环境+骨架+契约冻结；双人 demo（B 本地引擎跑通 / C 云端跑通） | 准备清单全完成 |
| W2–3 | **首期 P0 闭环**：登录→上传→质检→抠图换背景→证件照→作品保存下载 | A 全部 + B(F09/10,11,13,38) + C(F17,23,24,25,26,27,37) + D(F28–32) |
| W4–5 | 订单支付模拟、多方案、模板管理；扩展项启动（服装替换/写真头像/风格迁移） | 首期 27 项全亮 |
| W6 | 扩展 12 项收尾 + 联调测试 + 演示准备 + 验收材料 | 39 项全覆盖 |

---

## 四、准备工作清单（本周执行，完成项打勾汇报）

### 全员公共（每人都做）
- [ ] 注册 GitHub 账号，**把用户名发给组长**（受邀进仓库）
- [ ] 安装：Git、VS Code、Python 3.11+、Node 20+（前端任务者）
- [ ] 完成 Git 教程：clone → branch → commit → push → 发 PR（约 1 小时）
- [ ] 通读需求文档 + 本方案；记下自己的 F 编号清单
- [ ] 仓库建好后 clone 并跑通骨架（后端 `/docs` 页 + 前端欢迎页）

### 成员 A（账号·拍摄·检测·裁剪·任务路线）
- [ ] 学 Vue3 + Element Plus 基础（官方教程过一遍）
- [ ] 画 3 张页面原型图（首页上传/任务进度/作品详情，手绘或 Figma）
- [ ] 收集测试照片集：合格照、多人照、模糊照、遮挡照各 3–5 张（后续质检测试用）
- [ ] 预学：JWT 登录流程概念

### 成员 B（抠图·美颜 + 本地轻量扩散模型引擎 F38）
- [ ] `pip install rembg onnxruntime`，跑通人像抠图 demo（输出透明底 PNG，F09 验收标准）
- [ ] `pip install diffusers transformers accelerate`，下载 SD-Turbo 权重，跑通文生图 + 图生图各一张（F38 验收标准；无独显用 CPU 模式即可）
- [ ] 学 OpenCV：磨皮、白平衡、亮度对比度调整（F11/F13 的本地实现）
- [ ] 记录本地单张耗时（后面做云vs本地对比实验数据）

### 成员 C（生成类 + Qwen API 接入 F37）
- [ ] 注册阿里云并实名 → 开通百炼 → 创建 DashScope API Key（**只发给配置管理者，不进群不入库**）
- [ ] `pip install dashscope`，跑通三个 demo：qwen-image-3.0-pro 编辑、qwen-image-2.0 文生图、qwen3-vl-plus 质检
- [ ] 整理证件照规格表：1寸/2寸/小2寸 尺寸、分辨率、底色（白/蓝/红）
- [ ] 收集模板素材：学士服毕业照模板 10+ 张、职业照/写真风格参考图

### 成员 D（订单·支付·交付·后台）
- [ ] 学 FastAPI 入门 + SQLAlchemy 基础（官方 tutorial 走通）
- [ ] 画 ER 图：users/photos/tasks/works/orders/templates 六表关系
- [ ] 注册支付宝开放平台沙箱（或确定首期用模拟支付，验收注明）
- [ ] 画后台管理端页面原型：模板管理/订单管理/用户权限

### 组长（A 或指定 1 人）
- [ ] 创建 GitHub 仓库 `ai-photo-studio`，邀请 3 名协作者
- [ ] 设置 main 分支保护（必须 PR）；初始化仓库结构（骨架我已备好）
- [ ] 把两份 docx 移入 `docs/` 并提交

---

## 五、风险与对策（继承需求文档非功能要求）

| 风险 | 对策 |
|---|---|
| API 费用失控 | 服务端加每日调用上限；测试期用小尺寸 |
| 轻量本地引擎效果有限（SD1.5 为 2022 年模型） | 定位为免费兜底路线；质量演示以云端引擎为主；后续有 8G 显卡可平滑升级为 Qwen-Image-Edit（接口不变） |
| 前端同学进度慢 | 页面原型先行 + Element Plus 现成组件拼装 |
| 支付无法真实接入 | 需求文档允许：模拟支付 + 验收注明模拟方式 |
| 四人进度不齐 | 看板（Issues）每周五检查，卡住超过 2 天站会求助 |


2026-10-12：用户确认将图像编辑主力及对应验收要求由旧 Edit Plus 更新为 `qwen-image-3.0-pro`。文生图 `qwen-image-2.0`、质检 `qwen3-vl-plus` 保持原约定；旧模型失败记录保留，每日预算仍为 30。
