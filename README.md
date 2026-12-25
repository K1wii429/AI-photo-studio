# AI 照相馆（AI Photo Studio）

面向普通消费者、摄影师/运营客服及系统管理员的智能人像生成、实时暗房精修与数字交付全闭环 Web 平台。

- **业务闭环**：相机引导拍摄 / 上传 → MediaPipe 478 点双模式人脸质检 → 智能规格裁剪与合规核验 → 七模式实时本地暗房精修 / 云端与本地双引擎风格生成 → 作品多版本保存与相纸排版批量导出 → 防篡改订单计价、模拟支付交付、模拟客服与 RBAC 运营后台。
- **团队分工**：夏君旸（成员 A）、陈子豪（成员 B）、张裼旭（成员 C）、刘卓然（成员 D）。

---

## 一、核心功能一览

1. **账号鉴权与采集质检（F01–F08）**
   - 用户名 / 邮箱 / 手机号多凭证密码登录、PBKDF2 加密、JWT 鉴权、头像裁切与个人创作偏好持久化（空库首个注册用户自动成为 `admin` 管理员）。
   - WebRTC 摄像头实时取景引导、倒计时重拍、拖拽与 `Ctrl/⌘+V` 剪贴板粘贴上传。
   - **MediaPipe 478 点人脸主检测 + 重叠分块回退**：区分证件照 `strict` 严格模式与创意工作台 `creative` 宽松模式，内置官方 `backend/models/face_landmarker.task`（3.58 MB，SHA256 校验，仓库已随代码附带，拉取即用免翻墙）。
   - 支持一寸、二寸、小二寸、方形头像、竖版肖像五种规格自动构图裁剪。

2. **标准证件照专区、用途校验与批量排版导出（F17、F43、F45）**
   - 纯白 / 标准蓝 / 标准红三色换底、300 DPI 标准电子照与六寸排版图；支持「保留原衣」（纯本地确定性抠图合成）及云端白衬衫/深色正装换装。
   - F43 用途规则五项逐条合规校验（支持微信压缩 ±2px 容差），F45 单张原图一次抠图一键打包多规格与 5 寸 / 6 寸 / A4 相纸排版 ZIP。

3. **七模式实时防抖本地人像暗房（F09–F16）**
   - 胶片暗房锁屏布局（左侧预览常驻可视、右侧参数区内滚）+ 180 ms 防抖实时预览 + 720px LRU 透明前景缓存。
   - 覆盖**人像美颜、五官精修（CIE LAB 局部羽化蒙版零偏色）、局部修瑕（实时缩放像素级画笔轮廓）、姿态扶正、风格迁移、透明抠图（U2-Net）、背景替换（色调协调 + 投影）**，全链路内置 EXIF 转正与 Display P3 转 sRGB 色彩管理，跨模式切换自动提示保存。

4. **双引擎创意生成与异步任务编排（F18–F22、F25、F37–F39）**
   - 统一 `ImageEditProvider` 接口隔离双路线：
     - **云端引擎（F37，`DashScopeProvider`）**：支持 TokenDance（`qwen-image-2.1-pro` / `turbo`）与阿里云百炼（`qwen-image-3.0-pro` / `qwen-image-2.0`），持久化 `_cloud_job` 支持超时免重复计费重查与每日配额护栏。
     - **本地轻量扩散引擎（F38，`LocalDiffusionProvider`）**：支持 `diffusers` + `SD-Turbo`（CPU / CUDA 均可运行，内置中文摄影词转英文 CLIP 提示映射，支持自动识别 `backend/models/sd-turbo` 权重目录）。
   - 任务状态机支持 `pending → running → done / failed / cancelled`，完整支持运行中任务主动取消、失败重试与 1–4 方案对比；首页配备交互式「光影实验室」。

5. **作品版本管理、订单支付、模拟客服与 RBAC 后台（F23–F24、F26–F36）**
   - 作品支持二次微调、撤销/重做栈、按住与拖动对比、独立子版本派生、高清/六寸排版/水印分享下载。
   - 订单强制服务端实时计价（满 3 份 9 折，支持 `WELCOME10` / `STUDIO85` 优惠码叠加），模拟支付（`channel=mock`）覆盖成功、失败与待确认异常对账；全站右下角提供「订单与客服」悬浮窗并持久化保存反馈工单。
   - 完整实现 `/staff` 工作人员中心与 `/admin` 管理员后台（RBAC 三角色控制、模板增删改上下架与封面上传、作品审核、运营统计与分级审计日志），全站已升级为胶片暗房光学质感前端（初版完整保留于 `v1-original` 标签）。

---

## 二、小组成员拉取后如何跑通全部功能（核心 + 算法 + 本地扩散 + 云端）

> **前置环境**：Python **3.11+**（需支持 `datetime.UTC`），Node.js **20+**（推荐 20 / 22 LTS）。

### 方式一：一键脚本启动（推荐）

- **Windows PowerShell**：
  - 安装并启动**核心系统 + 478点质检 + OpenCV 七模式精修 + rembg 抠图 + 30 套风格模板**：
    ```powershell
    powershell -ExecutionPolicy Bypass -File .\start_windows.ps1
    ```
  - 若需**同时安装并下载本地 SD-Turbo 扩散模型权重（约 5 GB）**：
    ```powershell
    powershell -ExecutionPolicy Bypass -File .\start_windows.ps1 -WithLocalDiffusion
    ```
- **macOS / Linux**：
  ```bash
  chmod +x start_unix.sh
  ./start_unix.sh                  # 核心 + 本地算法 + rembg 抠图 + 模板
  ./start_unix.sh --with-diffusion # 额外安装并下载本地 SD-Turbo 扩散模型
  ```

---

### 方式二：分步手动配置（四层能力逐项激活）

#### 第 1 步：初始化环境变量文件
```powershell
# Windows PowerShell（macOS / Linux 请用 cp .env.example .env）
Copy-Item .env.example .env
```

#### 第 2 步：安装后端基础依赖与本地抠图/图像处理算法（必须）
包含 FastAPI、MediaPipe 478 点人脸质检、OpenCV 七模式暗房精修与 `rembg` U2-Net 抠图：
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt -r requirements-imaging.txt
python -m scripts.prepare_face_quality    # 校验随仓内置的 face_landmarker.task（秒过）
python -m scripts.seed_member_c_templates # 导入 30 张已上架校验模板与正装参考图
```

#### 第 3 步：激活本地轻量扩散模型（F38：SD-Turbo，离线免费）
多 GB 权重不入 Git，拉取后执行以下命令即可通过镜像自动下载并校验全部 3 个 `.safetensors` 官方 SHA256：
```powershell
# 仍在 backend 虚拟环境中执行
pip install -r requirements-ml.txt
python -m scripts.prepare_member_b_diffusion --mirror
```
> 下载至 `backend/models/sd-turbo` 后，`.env` 保持默认 `LOCAL_DIFFUSION_MODEL=stabilityai/sd-turbo` 即可**自动识别**，无需手写绝对路径；有 NVIDIA 显卡可将 `LOCAL_DIFFUSION_DEVICE` 改为 `cuda`。

#### 第 4 步：激活云端千问图像编辑（F37：TokenDance 或阿里云百炼）
真实 API Key 严禁入库（`.env` 已被 `.gitignore` 排除）。请向组内配置管理者私下获取密钥，编辑项目根目录 `.env` 并重启后端即可生效：
- **TokenDance 网关（推荐）**：
  ```ini
  CLOUD_PROVIDER=tokendance
  TOKENDANCE_API_KEY=sk-你的词元跳动密钥
  TOKENDANCE_IMAGE_MODEL=qwen-image-2.1-pro
  ```
- **阿里云百炼直连**：
  ```ini
  CLOUD_PROVIDER=dashscope
  DASHSCOPE_API_KEY=sk-你的阿里云百炼密钥
  QWEN_IMAGE_EDIT_MODEL=qwen-image-3.0-pro
  ```
> 未填写密钥时，本地全部算法、证件照、七模式暗房精修、订单与后台管理均可 100% 真实运行，云端路线会自动标注 Mock 模式。

#### 第 5 步：启动后端与前端服务
- 后端（在 `backend` 目录）：
  ```powershell
  uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
  ```
- 前端（新开终端，在 `frontend` 目录）：
  ```powershell
  cd frontend
  npm install
  npm run dev
  ```
访问 **http://127.0.0.1:5173** 体验完整照相馆，访问 **http://127.0.0.1:8000/docs** 查看 OpenAPI 接口文档。首次注册的第一个账号将自动成为 `admin`（管理员），可直接访问 `/staff` 与 `/admin`。

---

## 三、自动化测试与提交前自检

仓库配置了 GitHub Actions 双端流水线（`.github/workflows/ci.yml`），本地提交前请执行以下全部检查：

```powershell
# 后端代码静态检查（0 告警）与 212 项自动化测试
cd backend
ruff check app
pytest -q

# 前端 24 项逻辑单测与 Vite 生产构建
cd frontend
npm test
npm run build
```

> 历史初版视觉基线完整保留在 Git 标签 `v1-original`，如需对比可通过 `git checkout v1-original` 随时回溯。
