# GitHub 仓库创建与推送指南

> 操作人：组长（任意一名成员均可）。全程约 10 分钟。本机 Git 2.54 已安装、身份已配置。

## 第 1 步：创建远程仓库（网页）

1. 登录 [github.com](https://github.com) → 右上角 **+** → **New repository**
2. Repository name：`ai-photo-studio`
3. 可见性：**Private**（课程项目建议私有；想用分支保护功能见文末说明）
4. **不要勾选** "Add a README / .gitignore / license"——我们本地已经有这些文件，勾了会冲突
5. 点 **Create repository**，记下仓库地址，形如：
   `https://github.com/<你的用户名>/ai-photo-studio.git`

## 第 2 步：本地首次推送（在项目根目录 D:\软件工程 打开终端）

```bash
git init                          # 初始化本地仓库
git add .                         # 暂存全部文件（.gitignore 会自动排除 .env 等）
git commit -m "init: 项目文档与仓库骨架"
git branch -M main                # 主分支命名为 main
git remote add origin https://github.com/<你的用户名>/ai-photo-studio.git
git push -u origin main           # 首次推送
```

- 首次 push 会弹出 GitHub 登录窗口 → 选 **Login with a browser** 授权即可（凭据会被记住，以后不再问）
- 成功后刷新网页，就能看到 README 和 docs/ 目录

> 如果报错 `Please tell me who you are`，先执行：
> ```bash
> git config --global user.name "你的名字"
> git config --global user.email "你的邮箱"
> ```

## 第 3 步：邀请三位组员

仓库网页 → **Settings** → **Collaborators** → **Add people** → 输入对方 GitHub 用户名 → 发送邀请。
组员去邮箱/通知里点 **Accept invitation** 后即有推送权限。

## 第 4 步：组员克隆到本地

```bash
git clone https://github.com/<组长用户名>/ai-photo-studio.git
cd ai-photo-studio
```

## 第 5 步（建议当天做）：建立开发主分支

```bash
git checkout -b dev
git push -u origin dev
```

以后**所有人的 feature 分支都从 dev 拉、PR 也合回 dev**；dev 稳定后再合入 main。

---

## 日常开发循环（每人每天）

```bash
git checkout dev && git pull              # 1. 更新最新代码
git checkout -b feature/F07-face-quality  # 2. 一个功能编号一个分支
# ……写代码……
git add .
git commit -m "F07: 人脸质量检测接入VL模型"  # 3. commit 带功能编号
git push -u origin feature/F07-face-quality
# 4. 网页上发起 Pull Request（base: dev ← compare: feature/xxx）
# 5. 成员 C 统一 review 与验收，记录结论 → Merge
```

2026-10-13 分工更新：小组已线下确认由成员 C 统一负责全部审阅及合并把关。GitHub 不允许 PR 作者批准自己的 PR；如目标分支要求平台审批，作者自己的 PR 需其他成员提交审批。具体审阅结论应关联最新提交；分工调整本身不表示某个 PR 已获批准，不改变现有保护设置。

## 常见问题

| 问题 | 处理 |
|---|---|
| push 被拒 `fetch first` | 先 `git pull --rebase` 再 push |
| 中文文件名显示乱码 | `git config --global core.quotepath false` |
| 误提交 .env / 模型文件 | `git rm --cached 文件名` 后提交；**立即更换泄露的 API Key** |
| 想撤销未 push 的本地改动 | `git checkout -- 文件名`（谨慎，不可恢复） |

## 踩坑记录（本项目真实发生过，务必避免）

### 坑 1：`.gitignore` 的宽泛规则会把源码一起吞掉
曾经为了忽略下载的模型权重写了一条 `models/`，结果它匹配**任意层级**叫 `models` 的目录，把代码包 `backend/app/models/`（六张表的 ORM 定义）一起排除了：
- 文件从未进入仓库，但本地磁盘上有，所以本地怎么跑都正常
- CI 克隆下来没有这个目录 → `ImportError: cannot import name 'models' from 'app'`

**规矩**：忽略规则要锚定到具体路径，绝不用裸目录名。

```gitignore
❌ models/            # 会误伤任意层级的同名代码目录
✅ backend/models/    # 只忽略存放权重的目录
```

### 坑 2：ruff 默认遵守 `.gitignore`，错误会被双重掩盖
被忽略的目录连 lint 都会被跳过——`app/models/` 同时逃过了入库和代码检查。修好忽略规则后，里面藏着的 `UP017` 才现形。

### 坑 3：CI 报错先看是哪一步失败
在 Actions 里点进失败的 job，左侧列出的每一步（安装依赖 / 代码检查 / 测试）都有独立状态，**哪一步红就是哪一步的问题**，不要凭猜测改代码。

## 提交前自查三件套

```bash
# 1. 被忽略的路径里，只应该出现运行期产物（venv/缓存/数据库/上传图）
git status --ignored

# 2. 关键文件确实入库了（core.quotepath=false 解决中文名被显示成八进制的问题）
git -c core.quotepath=false ls-files backend/app

# 3. 最可靠：全新克隆一份，在克隆出来的代码上跑 CI 命令
git clone --depth 1 --branch dev <仓库地址> %TEMP%\verify
cd %TEMP%\verify\backend && ruff check app && pytest -q
```

> 第 3 条是排查 CI 问题的终极手段：本地"能跑"不代表仓库里"完整"。

## 关于分支保护（可选）

- 仓库若为 **Public**：Settings → Branches → Add branch protection rule → 勾选 *Require a pull request before merging* → 保存，main 即受保护
- 仓库若为 **Private** 且 GitHub 免费账号：分支保护不可用，用"约定"替代——所有人只往 dev 发 PR、组长唯一持有 main 的直推权限（自觉执行）
