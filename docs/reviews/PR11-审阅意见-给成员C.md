# PR #11 审阅意见（studentC → dev）—— 给成员C

> 审阅时间：2026-10-13 ｜ 审阅人：成员B（基于 `origin/dev...origin/studentC`，25 提交 / 138 文件 / +5162 行）
> 结论：**Request Changes** —— F37 后端质量很高，但有 2 个 blocker 需要处理，冲突 rebase 方案见下文。
> 冲突已用 `git merge-tree` 无副作用枚举：仅 3 个文件（`.gitignore`、`backend/app/models.py`、`backend/conftest.py`）。

## 一、值得肯定的（请在 PR 描述里保留这些设计）

- **F37 安全设计到位**：模板参考图路径限制（`is_relative_to(TEMPLATE_DIR)`，防任意文件读取）；输入 10MB / 格式白名单 / 24MP 三重校验 + `image.verify()`；consent 在 provider 层**二次强制**（不只靠 API 层）；`_images` 失败时清理已落盘的半成品
- `ModelUnavailableError` → fallback `qwen-image-2.0` 的降级链路
- `cloud_client.py`：httpx 带超时、SQLite `BEGIN IMMEDIATE` 并发安全的每日预算（`CLOUD_DAILY_LIMIT=30`，成本护栏）、下载 20MB 上限
- VL 质检：严格 JSON Schema（`CloudQuality` strict）+ 矛盾检测
- idphoto 路线**宁可报错也不造假**（rembg 不可用即失败，不返回假结果）——诚实性很好
- `create_task` 保留了质检门槛（`inspect_photo` 400 拦截，无回归）
- 无硬编码密钥；`docs/verification/studentC/` 真实验证证据齐全

## 二、🔴 Blocker 1：前端被静默从 Vue 切换成 React（需团队决策）

**证据**：
- `package.json` 删除了 `vue` / `vue-router` / `element-plus` / `axios` / `@vitejs/plugin-vue`，换上 `react` / `react-dom` / `react-router-dom` / `lucide-react`
- `vite.config.js` 只挂 react 插件；`index.html` 入口指向 `/src-react/main.jsx`
- 同时又修改了 8 个 Vue 文件（`router/index.js` 仍 import vue-router）——这些文件在当前分支**无法编译，是死代码**

**危害**：违反《技术方案》与分工文档的 Vue3 栈（成员A 的 F22、成员B 依赖的 F23 滑杆都在 Vue 侧）；`npm run build` 因 Vue 文件不参与打包而**大概率仍然绿灯，掩盖问题**。

**两个选项（请团队商定）**：
- a) 全队转 React：需同步修改技术方案/分工文档，成本高，不推荐
- b) **推荐**：React 玻璃拟态原型移至 `prototypes/react-glass-studio/`（或独立分支）留作设计参考；恢复 Vue 栈为生产前端；把 Vue 侧的真实改动（`ImageEditor.vue`、`PrivateImage.vue`、`WorkDetailView.vue`、`api/index.js`、`router`、`TaskView`/`WorksView`）保留到 Vue 应用

## 三、🔴 Blocker 2：`.gitignore` 冲突解法绝不能用你分支的写法

你的 `.gitignore` 一侧写了**未锚定的 `models/`**——这正是之前导致 `backend/app/models/` 代码包被静默忽略、CI `ImportError` + ruff 双重屏蔽的坑（ruff 尊重 .gitignore，会双重失效）。

**解法**：以 dev 侧为底（锚定的 `backend/models/` + 警告注释），仅追加你需要的 `backend/template_assets/`。

## 四、三个冲突文件的具体解法（rebase 时照做）

| 文件 | 冲突类型 | 解法 |
|---|---|---|
| `.gitignore` | content | dev 侧为底 + 追加 `backend/template_assets/`（见上文 Blocker 2） |
| `backend/app/models.py` | modify/delete | **维持删除**（dev 以 `models/` 包为准）。把你的 **Work 新字段**（`category`/`result_index`/`edit_params`/`source_path`/`source_work_id`）移植进 `backend/app/models/entities.py` 的 `Work` |
| `backend/conftest.py` | content | **整体取 dev 侧**（`_dispose_engine_at_exit` + `ignore_cleanup_errors`，CI 已验证）；你的 7 个新测试只用 `client`/`fresh_database`，无 C-only fixture 依赖，取 dev 侧后可直接跑 |

## 五、与成员B 成果的叠加冲突（先合 B 的 PR，你再 rebase）

成员B 的分支 `feature/B-local-imaging` 已推送（F09 抠图 / F10 背景合成 / F11+F13 美颜光照 / F38 本地扩散引擎，pytest 38 全绿）。合入 dev 后你 rebase 还需处理三处：

1. **`backend/app/services/imaging.py`**：B 全量重写了此文件。**取 B 的结构**，把你两个真贡献移植进去：
   - `prepare_matting_runtime()`（conda 环境 MSVC DLL 预加载，真实修复，保留）
   - session 显式化 → 改成模块级缓存（`lru_cache`）。注意：你现在 `remove(..., session=new_session('u2net'))` **每次调用都重载 176MB 模型**，B 版已改为 `lru_cache` 缓存的单例 session，直接采用
2. **`backend/app/api/ai.py`**：两边改动**都保留**（你的 matting 派生 Photo 持久化 + `create_task` 类别推断/idphoto 强制 local；B 的 `/api/ai/beautify` 与 `/api/ai/replace-background` 端点）
3. **`backend/app/schemas.py`**：两边新增**都保留**（你的 `WorkUpdateIn`/`EditParams`/`small_two_inch`；B 的 `Beautify*`/`ReplaceBackground*`），预计 `MattingOut` 附近有一处小冲突，手动合并即可

## 六、次要建议（非阻塞）

1. `check_quality` 签名与 base 契约不一致（你加了 keyword-only `consent`；B 的 local 版没有）→ 建议统一为 `check_quality(self, image_path, *, consent=False)`
2. 你的 `requirements-imaging.txt` 与 B 的 `requirements-ml.txt` 概念重复 → 合并成一个文件；你侧的 `onnxruntime==1.23.2; sys_platform == "win32"` 精细 pin 值得采纳
3. `TaskParams.background`（white/blue/red）与 B 的 `ReplaceBackgroundIn` 颜色枚举（多 gray/gradient）不一致 → 统一枚举，避免前端两套取值
4. 确认 `qwen-image-3.0-pro` 单价 vs 技术方案里 `edit-plus` ¥0.2/张 的假设（你侧《百炼使用指南》应有记录，若有出入同步更新技术方案第 12 节）
5. `@playwright/test` devDep 会明显拖慢 `npm install`；若暂不做 e2e 建议移除
6. `docs/verification/studentC/` 里的 verification JSON 建议在 PR 描述里链接说明（答辩时是加分证据）

## 七、处理流程

```bash
# 1. 等 feature/B-local-imaging 合入 dev 后：
git checkout studentC && git fetch origin
git rebase origin/dev   # 或 merge origin/dev，按团队习惯（文档约定 rebase）
# 2. 按第四节解冲突（3 个文件）+ 第五节叠加冲突（B 合入后出现）
# 3. 自查三件套：
cd backend && ruff check app tests && pytest -q
cd ../frontend && npm run build
# 4. push 更新 PR
```
