# 成员 C 开发与验收记录

分支：studentC。姓名：张裼旭。功能范围：F17–F20、F23–F27、F37。

代码已推送到 `origin/studentC`；[草稿 PR #11](https://github.com/K1wii429/AI-photo-studio/pull/11) 指向 `dev`。功能 Issue：F17–F20 为 #1–#4，F23–F27 为 #5–#9，F37 为 #10。

当前状态（2026-10-13）：**成员 C 功能、素材与真实模型场景已有验收证据，等待负责人对最新 PR 给出审阅结论，尚未合并。** 当前编辑主力为用户确认的 `qwen-image-3.0-pro`；文生图为 `qwen-image-2.0`，视觉质检为 `qwen3-vl-plus`。已有 21 张核验素材，其中毕业参考 14 张；详情见 [素材清单](成员C-模板素材清单.md)。密钥只在本机忽略的 `.env` 中。下文带日期的旧 Edit Plus 失败、额度限制和旧界面记录保留作为历史，当前证据优先查阅 [最新 B/C 联调说明](verification/studentC/bc-2026-10-12/README.md)。

## 逐项交付与限制

| 功能 | 当前行为 | 可核查的证据 | 效果或环境限制 |
|---|---|---|---|
| F17 | 一寸/二寸/小二寸、白蓝红底、单张/六寸排版，真实本地抠图合成 | [完整九张规格与底色流水线](verification/studentC/2026-10-12-id-pipeline.json)、[对照图](verification/studentC/2026-10-12-id-pipeline-contact.jpg)、[Vue 下载与保存](verification/studentC/vue-2026-10-12/integration.json) | 发丝边缘略软；上游 Haar 会误检部分输入；不保证官方审核合格 |
| F18–F20 | 职业照、写真、头像的真实模板场景生成；头像 512px | [职业照四张](verification/studentC/cloud-scenes-20261013-180131/results.json)、[新中式写真](verification/studentC/cloud-scenes-20261013-180327/results.json)、[头像](verification/studentC/cloud-scenes-20261013-175638/results.json)，均 mock=false，样张已人工查看 | 人物保持是人工观感检查，局部调整不保证每个细节精准遵循 |
| F23–F24 | 亮度/对比度/美颜、背景、裁剪、对比缩放、撤销重做、恢复原图、另存版本；透明图片保留 Alpha | [Vue 编辑流程](verification/studentC/vue-2026-10-12/integration.json)、[透明编辑下载](verification/studentC/bc-2026-10-12/transparent-edit-download.json)、对应后端/历史测试 | 移动端为浏览器视口检查，未覆盖所有实机 |
| F25 | n=1–4 返回独立结果，按 result_index 保存所选方案 | [真实四方案保存第四张且下载一致](verification/studentC/cloud-scenes-20261013-180131/results.json)，Vue 本地第二方案保存见上述流程 | 本次职业照四张构图相近，不宣称四种明显不同风格 |
| F26 | 类别筛选、详情、改名、删除、重新编辑；保护订单/图片引用与版本关系 | test_studio_works.py 覆盖 CRUD/归属/引用/迁移，Vue 详情读取真实接口、显示创建时间/选中方案/版本来源，并验证改名分类后数据更新 | 有订单引用的作品需按订单售后流程处理，不能直接删除 |
| F27 | 私有高清、带水印分享图、六寸排版、Web Share 与下载降级 | Vue 浏览器下载记录、文件哈希/尺寸/300DPI、水印/权限测试；2026-10-12 用户确认真实系统分享面板出现 | 未发送到第三方接收方；浏览器不支持分享时下载分享图 |
| F37 | 三个真实模型接口、授权、每日配额、有界重试、受限下载、Qwen 3.0 持久化异步编号与重新查询 | 10 月 10 日真实 VL/文生图记录及文件；10 月 13 日 3.0 Pro 三场景；[浏览器原编号恢复](verification/studentC/bc-2026-10-12/cloud-requery-ui.json)前后预算均 8/30；130 项回归通过 | 旧同步超时不能推断未计费；云端编号和下载有有效期，过期不会自动重复生成 |

## 当前审阅分工

2026-10-13 用户确认小组线下决定由成员 C（张裼旭）统一负责全部代码审阅、功能验收与合并把关。该分工更新原来的任意组员审阅约定，具体 PR 仍应记录对应提交和结论。GitHub 不允许作者 Approve 自己的 PR；若分支规则强制审批，作者自己的 PR 需要其他成员提交平台审批。尚未修改仓库权限、保护规则或合并 PR。此前旧提交的 Request Changes 不等同于最新提交批准。

开发数据库曾被错误测试启动顺序重建；已从 10 月 12 日 20:04 的本机备份恢复并增加路径保护。不能证明该备份之后的新增记录全部恢复；事故与恢复范围详见 B/C 联调说明。

## 测试与页面证据

开发前基线：后端原有 16 项测试通过；前端 npm ci 后构建通过。

2026-10-10 后端全量测试 52 项通过，Ruff 检查通过；前端编辑历史与生成路线测试 2 项和 Vite 构建通过。模板图公开读取、下架失效、按模板分类保存作品及素材校验/重复导入已加入测试。模板导入命令在隔离数据库首次导入 1 张、再次导入 0 张。Windows ONNX Runtime 启动和模型不可用时的精确回退也有回归测试。证件照任务现统一记录本地路线，模板选择同样生效，进行中也不会误标为模拟或云端；页面显示“本地 · 证件照抠图合成”。

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check app tests conftest.py
cd ../frontend
node --test src/lib/*.test.js
npm run build
```

前端构建和编辑历史测试已通过。Vite 提示现有主包超过 500 kB；不影响构建成功，后续仍可优化加载方式。当前 FastAPI/Starlette 测试客户端有 httpx 兼容弃用提示。

### 2026-10-10 真实云端调用记录

首次调用使用截图中北京业务空间专属 DashScope 地址和用户提供的工作空间密钥，进程内临时配置、不写入文件；关闭自动重试。此后用户轮换密钥并写入仅在本机存在的 `.env`，追加验证。每日预算库计入失败尝试，以免超出项目设置的上限。

| 动作 | 模型 | 结果 |
|---|---|---|
| 人脸质检 | `qwen3-vl-plus` | 真实返回 `passed=true, face_count=1, issues=[]`，测试图为仓库公开 astronaut fixture |
| 文生图 | `qwen-image-2.0` | 真实生成 1024×1024 PNG，已下载并人工查看为无人摄影棚背景；本地文件 `backend/outputs/cloud_0f4ba9a26e0d4b69baa75bfe20fa2b00.png`，SHA-256 `971235ef6acf99c1931f7f0de00cc2de8e175e0745567f03ff3ad07a86ca283e` |
| 指定图像编辑 | `qwen-image-edit-plus` | 当前业务空间 HTTP 404，错误码 `InvalidParameter`，服务信息 `Model not exist.`；不能记为成功 |
| 替代图像编辑 | `qwen-image-2.0` | 真实生成 1024×1024 PNG，文件 `backend/outputs/cloud_5b68a57c40f24f1f97164df61bafa51b.png`，SHA-256 `5ed1c926d9a58ff5fcf252a070bab9c4bcfa11b6afbc662b5bfa5106a564cd92`；人工查看服装/背景已改变，但年龄观感与原图有差异，身份保持尚未通过 |
| 新密钥验证 | `qwen3-vl-plus` | 公开 astronaut fixture 质检真实成功，`mock=false` |
| 自动回退验证 | `qwen-image-edit-plus` → `qwen-image-2.0` | Edit Plus 别名、两个明确版本号及北京旧域名均返回 Model not exist；启用精确回退后真实编辑成功，输出 `backend/outputs/cloud_a7fb7a66487443069842bf6d45775db6.png`；人工查看商务服装已出现，但年龄与原图明显不同，身份保持仍不合格 |

真实文生图首次返回的图片位于 `dashscope-0484.oss-accelerate.aliyuncs.com`，原下载白名单拒绝了该可信地址；已扩展仅允许该类阿里云加速域名并补回归测试。未记录签名下载链接或密钥。图片文件、每日预算库和 `.env` 不随 Git 提交。控制台核验：北京默认业务空间可搜索到 `qwen-image-edit-plus`，显示剩余免费额度，密钥权限为“全部”；先前关于“必须开通此模型”的判断已撤回。

同日通过北京业务空间专属域名调用[官方只读模型授权接口](https://help.aliyun.com/zh/model-studio/list-model-permissions)：精确查询 `qwen-image-edit-plus`，`AUTHORIZED` 与 `AUTHORIZABLE` 两种范围均返回 HTTP 200、`success=true`、总数 0；模糊查询 `qwen-image` 时，`AUTHORIZABLE` 返回 10 个模型，包含 `qwen-image-2.0`，不含 Edit Plus。这能确认当前业务空间的授权列表没有该模型，不能单独证明是下线、业务空间差异还是其他服务端原因。今天的项目每日调用上限已用满，没有继续发起生成请求。

浏览器使用临时隔离数据库和公开许可 astronaut.jpg，不使用个人照片。已实操：登录、上传、质检、职业照三方案、选中第二张、保存并编辑、亮度/对比度、撤销/重做、改名、保存新版本、相册中看到原始与编辑版本。生成明确标注 mock。

截图：[桌面编辑对比](verification/studentC/editor-desktop.png)。默认窄视口已观察到比较图改为上下排列，桌面宽度显示并排。

2026-10-10 使用 Playwright CLI、隔离 SQLite 数据库、公开 astronaut fixture 和禁用真实云端密钥的 mock 路线，再次完成注册、上传、质检、生成、保存作品和详情页操作。浏览器高清下载事件捕获 `AI照相馆-1-hd.jpg`，文件 512×512、300 DPI、非空；强制关闭浏览器 `canShare` 能力后的降级下载事件捕获 `AI照相馆-1-share.jpg`，图上可见“AI照相馆”水印。模拟支持系统分享时，`navigator.share` 收到一个 `image/jpeg` 文件。浏览器原生系统分享面板仍未人工验收。隔离数据库中为作品 1 创建订单后，页面删除请求返回 409、显示“作品关联订单，请先通过订单/售后流程处理”并保留卡片；同图但无订单引用的作品 2 删除请求返回 200，卡片消失。该过程仅验证页面和 API，生成结果明确为 mock。

同一隔离账号再次执行证件照：公开 astronaut fixture 经真实本地抠图与蓝底小二寸合成，任务 `mock=false`；从页面保存证件照作品并点击“六寸排版下载”，浏览器捕获 `AI照相馆-2-sheet.jpg`，263880 字节、1795×1205、300 DPI，人工查看为四张小二寸蓝底照片及留白。[浏览器下载样张](verification/studentC/idphoto-six-inch-browser.jpg)。该结果不等同于官方证件照审核合格。

### 2026-10-11 补充回归与云端证据

修复窄屏头部与授权长文案造成的横向溢出：头部在 600px 以下改用网格排列，导航单独成行，授权复选框允许换行。使用现有隔离 QA 数据库和测试账号，通过 Playwright 在 320、390、1440px 三种宽度分别打开工作台、任务页、相册及作品详情。12 个组合的文档宽度均等于视口宽度，头部和主内容没有越界元素。390px 编辑页的前后对比上下排列，按钮换行可见；该验证是浏览器视口检查，不等同于手机实机验收。

证据：[窄屏回归摘要](verification/studentC/2026-10-11-mobile.json)、[移动端作品编辑](verification/studentC/editor-mobile.png)、[移动端工作台](verification/studentC/home-mobile.png)。退出登录验证：此前页面有 2 张 blob 图片，退出后为 0 张，登录 token 已移除，2 个对象 URL 均调用释放。

同日重新执行后端全量测试，52 项通过；Ruff 通过；前端 2 项测试及 Vite 构建通过。仍有已有的 Starlette/httpx 弃用提醒和 Vite 主包体积提醒。

真实云端补充：使用公开 astronaut fixture、关闭自动重试，`qwen-image-2.0` 一次请求 n=2，6.56 秒返回两张 1024×1024 独立 PNG。输出文件为 `backend/outputs/cloud_cb7de33d834847c3b7f2426b036ec507.png`（SHA-256 `1d09f3ecd23babc29f7607f138c60969f7cdb98b07aece02ffc366652cefd00e`）及 `backend/outputs/cloud_9313de9656f540dc8e1da539517d2f6f.png`（SHA-256 `1ab2a831e7997ea6fe3e99fc9831992392c03d39f2f57492b164e4b37dee7ffc`）。人工查看为不同构图，商务服装和浅灰背景已生成，但人物年龄明显偏离原图，身份保持仍不通过。

为排查模型差异，另以相同公开样本进行一次 `qwen-image-2.0-pro` n=1 诊断调用，14.19 秒生成 `backend/outputs/cloud_c6a1c4987cd44a4eb4f034f8ab8806d5.png`，1024×1024，SHA-256 `9bfda7a584f28447ed8240ccd9731d89b615ed5926c0d96f9ce39fb7b2fa44ec`。人工查看仍明显改变年龄，不能作为身份保持通过证据。该调用仅为进程内诊断，没有改变项目默认编辑模型，也不能替代指定 Edit Plus 模型验收。


补充一个合成人像对照样本：使用本机已筛选的 `portrait-ai-01.png`，无人物模板参考图，保持五官、年龄、表情的明确指令，仅更改服装与背景。`qwen-image-2.0` 在 9.10 秒返回一张 832×1248 图片 `backend/outputs/cloud_8abdafab245146158a50a98ff46edf62.png`，SHA-256 `3904e2321743330695607daae32190d8bc7ad615d74a8b94fc0f412f29983a11`。人工查看服装与背景符合指令，但新增面部纹理、年龄观感和面部轮廓仍有差异。失败不限于 astronaut 单个公开样本，原因还不能直接归于该样本或模型对其身份的识别。[完整请求与输出摘要](verification/studentC/2026-10-11-identity-control.json)不包含密钥或签名 URL。

### F23 背景与裁剪补充

原始需求文档 F23 包括背景与裁剪，作品编辑现已补齐：白/蓝/红底、按各边比例裁剪（每边 0–45%），与亮度/对比度/美颜共同进入撤销与重做。预览和保存使用同一渲染函数，重新打开版本从未裁剪来源重建效果；恢复原图重置所有参数。真实抠图的 PNG 按源文件路径、修改时间及大小缓存最多四份；重叠请求不会重复加载抠图模型，临时文件在读取后清理。没有真实抠图时返回 400，不产生假成功版本。

新增三项回归测试先在旧接口上返回 422，补齐后通过：验证裁剪像素、300 DPI、版本重开不累计裁剪、非法参数拒绝；背景真实 alpha 合成、原文件保留、前景复用、他人请求拒绝；mock 抠图拒绝及临时文件清理。后端全量 **55 项通过**、Ruff 通过，前端 2 项测试及构建通过。

在隔离浏览器与真实本地 U2Net 中，作品 2 的顶部裁剪设为 10%，撤销回到 0%，重做回到 10%；改白底后预览返回 200。保存为作品 3，重新打开仍恢复白底与顶部 10% 裁剪。浏览器高清下载为 390×510、300 DPI、角落像素 (255,255,255)；恢复原图后预览恢复 390×567。新增编辑页在 320、390、1440px 下文档宽度等于视口宽度。

证据：[白底与裁剪编辑页](verification/studentC/background-crop-mobile.png)、[浏览器高清样张](verification/studentC/background-crop-hd.jpg)。样张经过手动裁剪，尺寸不属于标准证件照规格，不能用于六寸证件照排版。

### 证件照失败处理与人像边缘补充

2026-10-11：全透明抠图前景现在明确失败，避免生成纯底色的假成功证件照。抠图派生文件仅接受 `/files/outputs/` 下的直接文件名，路径验证通过后才登记待清理文件，避免异常 `/files/uploads/` 返回误删输出目录中的同名无关文件。两项回归先在旧实现失败，修复后通过。后端全量 **57项通过**，Ruff通过；主前端2项测试和Vite构建通过，现有主包体积提醒保留。

使用 `python -m scripts.verify_member_c_matting` 实跑真实本地U2Net，对职业照、花园写真、托腮长发肖像三个合成人像输出三种规格×三种底色，共27张JPEG，逐张验证像素与300 DPI，并记录真实alpha范围、半透明像素和SHA-256。检查图可见主体保留完整，但写真/长发发丝有少量背景残色，托腮侧身照片经直接居中规格合成会切掉部分头部，不适合作为证件照构图。此脚本验证前景合成服务，未执行F17正式人脸定位裁剪流水线，不能作为此类姿态证件照合格的证据。

证据：[抠图对照图](verification/studentC/2026-10-11-matting-contact.jpg)、[27张输出检查摘要](verification/studentC/2026-10-11-matting.json)。原始模型输出在本机忽略目录 `backend/outputs/memberC-matting-qa/`。第三样本来自本机独立前端原型生成素材，运行脚本需要该文件；这些输入均为虚构成人素材。

GitHub公开API限流且连接器传输故障后，使用本机已有GitHub凭据成功读取PR #11：open、draft=true、base=dev、reviews=[]。尚无其他组员审阅，保持草稿、不合并。

## 配置与真实验收命令

仅在根目录本地 `.env` 写入密钥。北京默认 `DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/api/v1`；新加坡或业务空间域名需与密钥地域一致。配置每日预算 `CLOUD_DAILY_LIMIT`，失败尝试按预算计数，防止重试超支。

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.providers.cloud_demo edit --image "本人已授权照片的绝对路径" --consent --prompt "保持人物身份，生成职业形象照"
.\.venv\Scripts\python.exe -m app.providers.cloud_demo text --prompt "自然明亮的职业人像摄影棚背景，不包含人物"
.\.venv\Scripts\python.exe -m app.providers.cloud_demo quality --image "本人已授权照片的绝对路径" --consent
```

未配置时命令实际退出 2，并明确提示无法真实验收。命令会显示实际使用的编辑模型；目前指定 Edit Plus 模型服务仍返回 Model not exist，不能将回退模型或 mock 结果记为三个指定模型全部完成。

生产 Provider 使用官方 HTTP 契约：已检查 DashScope 1.27.7 源码，其连接恢复分支会自动重发。为避免结果未知的生成请求再次计费，C 客户端自行控制传输，仅对明确 429/503 有界重试。SDK 已安装用于参考官方示例。

参考：[百炼图像编辑](https://help.aliyun.com/zh/model-studio/qwen-image-edit-api)、[文生图](https://help.aliyun.com/zh/model-studio/qwen-image-api)、[rembg 官方项目](https://github.com/danielgatis/rembg)。

## 协作接口变化

- Work 请求增加 result_index，默认 0 保持兼容；响应增加类别、编辑参数和来源。
- 已有 SQLite 作品表采用增量迁移，两次运行不破坏数据。
- `/files/uploads`、`/files/outputs` 改为 Bearer 鉴权读取，前端 PrivateImage 获取 blob。上架模板图片 `/files/templates` 可公开读取，下架后失效；订单交付地址仍需带登录授权读取，不能作为公开分享链接。
- F09 抠图结果新增照片归属记录，避免资源鉴权后本人无法读取派生图；没有替代 B 的抠图模型实现。
- TaskParams 新增 small_two_inch/background；C 场景生成保留 A 的状态机及既有回归。

## 未完成项

- 已安装本地 CPU 抠图依赖，在 Windows/Conda 环境预加载系统 MSVC 运行库，使用 `u2net` 真正抠图；公开 astronaut 测试图的三色小二寸输出均为 390×567、300 DPI、非 mock。已补测三张合成人像，见下方边缘检查；长发仍有少量背景残色，复杂背景质量不宜宣称全部合格。
- 已取得并核对 15 张参考图（13 张学士服、1 张职业照、1 张写真），以 manifest 校验并导入本地模板表；重复导入 0 张。实际调用公开模板接口，三类分别返回 13、1、1 张，对应图片均返回 HTTP 200。来源、人工筛选与不合格批次见 `docs/成员C-模板素材清单.md`。原图在忽略目录，不随 Git 提交。
- 用户已批准将编辑模型要求更新为 `qwen-image-3.0-pro`；继续以新模型验证职业/写真/头像身份保持与多方案效果，旧 Edit Plus 失败保留为历史记录。
- 手机实机分享及剩余页面边界验证（用户已确认电脑系统分享面板出现）；浏览器高清下载、分享图降级下载、证件照六寸排版下载和订单关联删除提示已通过。
- PR 至少一名其他组员 review 后才能合并；当前仍为草稿。

以上项完成前，本记录不代表成员 C 全部工作已完成。

## 2026-10-12图像编辑文档对齐

按用户指定的千问图像编辑指南核对后，补齐下载白名单中的字母标识与地域OSS格式，收紧旧result主机宽泛匹配；保留HTTPS、端口、跳转与大小限制。模板输入明确图1保留身份、图2仅参考风格，不能采用图2人物面部。相关4项新检查先失败后通过；全量后端66项与Ruff通过。

验收脚本Windows重复运行已修复，默认只需两张已交接模板素材；额外人像通过--extra-image提供。默认运行及含额外人像连续两次均成功。最新[抠图检查摘要](verification/studentC/2026-10-12-matting.json)与[对照图](verification/studentC/2026-10-12-matting-contact.jpg)记录27张输出；证件照官方构图与发丝残色限制仍保留。详见[指南核对记录](成员C-图像编辑文档核对.md)。


真实模板对照：2026-10-12采用花园写真合成人像为图1、职业照参考为图2，加入明确身份/年龄约束，n=3、关闭自动重试。指定Edit Plus依旧不可调用，实际由qwen-image-2.0回退，在15.47秒内返回三张832×1248独立PNG（文件及哈希见摘要）。人工检查：西装、白衬衫与灰底符合要求，但面部新增纹理、发型和表情与原图有较明显差异，身份保持仍不通过。新指令及三方案成功不能替代指定模型/身份验收。

证据：[真实三方案请求与输出摘要](verification/studentC/2026-10-12-template-identity.json)、[原图与三方案对照](verification/studentC/2026-10-12-template-identity-contact.jpg)。该轮失败尝试3份额度加回退3份共计6/30，未绕过预算。

## 2026-10-12 四方案真实输出检查

使用同一合成人像、仅修改背景的单图请求验证n=4。第一次提示词包含“输出4个方案”，实际返回四张不同哈希的文件，但第四张是四宫格，不能算四张可用的单人照片。保留[失败摘要](verification/studentC/2026-10-12-four-options.json)与[检查图](verification/studentC/2026-10-12-four-options-contact.jpg)。

第二次由API参数n=4控制数量，提示词只描述单张连续照片并禁止拼图，返回四张832×1248、不同哈希的单人PNG，逐张检查无拼图。实际仍为qwen-image-2.0回退，指定Edit Plus未成功。第一、第四方案视觉很接近，第二、第三方案仍改变年龄观感、面部和表情；文件独立不能证明方案多样性或身份保持合格。详见[第二轮摘要](verification/studentC/2026-10-12-four-single-images.json)与[对照图](verification/studentC/2026-10-12-four-single-images-contact.jpg)。

两轮均关闭自动重试、保留正常预算；加上此前三方案请求，今日总记录22/30（包含不可用模型的失败预留）。F25的真实n=4数量与单张照片形式已有证据，但身份保持及有效方案差异尚未通过，成员C整体任务仍未完成。

## 2026-10-12 证件照正式流水线检查

以已交接的professional-ai-01.png合成人像直接执行生产服务generate，category=idphoto，分别指定one_inch、two_inch、small_two_inch，每次n=3且从white开始。实际执行OpenCV单人质量检测、人脸定位裁剪、真实U2Net抠图、白/蓝/红底合成与JPEG保存，未替换或模拟检测与抠图。九张输出分别为295×413、413×579、390×567，均300 DPI且mock=false，文件与哈希见[完整流水线摘要](verification/studentC/2026-10-12-id-pipeline.json)。

逐张查看[九张规格与底色对照](verification/studentC/2026-10-12-id-pipeline-contact.jpg)：头部、肩部可见，底色正确；小二寸头顶留白较窄、发丝边缘略软。该样本通过完整功能流水线检查，但未获独立证件办理标准认证，不能泛化为任意输入合格。另一张单人花园写真被上游Haar检测为三张人脸而拒绝，摘要保留其检测结果；这是上游输入检测的已知限制，本次未修改其他成员负责的检测实现。


## 2026-10-12：3.0 Pro 模型要求更新与实测

用户明确确认采用 `qwen-image-3.0-pro`，同步代码默认值、配置示例、本机忽略配置、实施分工、技术方案和设计文件。旧 Edit Plus 不再作为当前指定模型的门槛，旧失败证据仍保留。文生图和 VL 模型不变。回退仍仅限模型不存在错误；回退输出不得计作 3.0 Pro 通过。

- 只读模型列表 HTTP 200，共 175 项，包含 3.0 Pro、不包含旧 Edit Plus：[模型列表摘要](verification/studentC/2026-10-12-model-list-audit.json)。
- 职业照单样本：3.0 Pro 无回退、无自动重试，输出 1664×2496、非 Mock。人工对照发现五官、脸型和年龄接近源图，深色西装和浅灰摄影棚符合指令；姿态、光照和发丝仍有变化。[请求和哈希](verification/studentC/2026-10-12-3pro-identity.json)、[对照图](verification/studentC/2026-10-12-3pro-identity-contact.jpg)。
- 写真：直接调用生产 `studio_generation.generate`，3.0 Pro 返回 1664×2496、非 Mock。身份观感接近源图，但源图已为花园写真，场景改动较小，不能证明明显风格转换。[生产场景记录](verification/studentC/2026-10-12-3pro-scenarios.json)、[对照图](verification/studentC/2026-10-12-3pro-scenarios-contact.jpg)。
- 随后头像 n=1、职业照 n=4 被本机每日预算保护拒绝，未发出云端请求。当前 2026-10-12 计数 30/30；每日计数包含失败请求，不等同于账单张数。保持预算不变，没有重置计数。新模型头像、有效多方案差异及模板参考图效果仍待真实验收。

以上是有限合成人像样本的人工检查，不代表所有人物或所有姿态均能保持身份。草稿 PR 继续等待另一名组员审阅。

本轮修改后重新验证：后端 66 项测试通过，Ruff 通过；前端 5 项测试通过，Vite 生产构建通过。后端已重启加载 3.0 Pro 配置。未将因预算拦截的两个场景计为成功。


## 2026-10-12：头像多结果失败清理

复现生产头像转换流程的异常边界：第二张保存失败时，旧代码会删除模型原始结果，但遗留第一张已转换的头像。新增注入保存异常的回归测试先失败，补齐异常清理后通过；源图字节保持不变，成功路径保留 512×512、300 DPI 的转换结果并删除原始生成临时图。后端全量 68 项测试通过，Ruff 通过。本轮不调用云端，不能替代尚未通过的 3.0 Pro 头像和多方案视觉验收。


## 2026-10-12：dev 分支兼容与冲突处理

用户通知已审阅后，GitHub API 当时仍返回 reviews=0、草稿且 mergeable_state=dirty，尚不能声称审阅门槛通过。同步 dev 的 ORM 包结构，保留其关系和时间字段，将 C 的类别/结果索引/编辑参数/来源版本字段迁入 entities.py；合并测试隔离、忽略规则与上游 Windows 人脸模型加载修复。模板素材仍忽略，ORM 源码包不再误忽略。

新增旧 works/orders/templates 时间列迁移检查先失败后通过；增量迁移可重复运行、保留旧行，未知历史创建时间回填迁移时间。以真实开发数据库副本连续迁移两次，ORM 读取成功，作品 1、订单 0、模板 15 的行数保持不变；临时副本已清理。后端 69 项测试、Ruff 通过，前端 5 项测试及生产构建通过。未将此兼容修复视为云端视觉验收通过。


## 2026-10-12：审阅意见中的 Provider 质检契约

统一调用方使用 check_quality(image_path, consent=True) 时，本地 Provider 原签名拒绝 consent，契约回归测试先失败。抽象基类和本地占位实现补齐 keyword-only consent=False，与云端签名一致；本地不上传图片，云端保留发送前的授权检查。测试仍明确本地质检为 Mock，没有把占位结果当作真实质量检测。后端全量 71 项测试、Ruff 通过。本轮无云端调用。

用户看过独立 Vue 预览后，已明确选择将全部视觉与功能移植回原生 Vue。不能将“审阅提交”记作“批准合并”；成员 B 的 Request Changes 仍需针对新提交复审。抠图 session 缓存建议待核对 B 的实现及接口叠加后处理，不直接替换 B 的整体图像管线。

## 2026-10-12 完整 Vue 迁移与首页轮播验证

生产入口为 `frontend/src/production-main.js`，路由为 `production-router.js`。首页、风格探索、创作、任务列表/结果、编辑、作品、订单/详情、个人中心、登录/注册、帮助、管理员七个页面及工作人员工作台全部改为原生 Vue；生产依赖及入口不再引用 React。原 React 实现独立保存在 `prototypes/react-reference/`，开发端口 5176，公共图片和视频复用 `frontend/public/`。旧 Vue 与 React 源码从生产源码目录移出，历史可由 Git 恢复。

保留摄影视觉、暗色背景、暖白按钮、字体字号层级、留白及卡片样式。导航采用 22px 背景模糊、半透明渐变、玻璃边缘高光和内阴影。首页两版均每 6 秒自动切换、支持手动切换；轮播控件悬停/键盘聚焦、页面隐藏时暂停，减少动态效果设置下仅手动切换。第二、三张竖图使用 `contain` 保留完整构图，并通过模糊背景填充周围空间。独立旧 Vue 预览的轮播也同步修复；本机 5175 现在运行完整生产 Vue 页面。

隔离联调使用 `qa_browser.db`、独立签名密钥及关闭的云端密钥，没有新增付费模型调用。新建证件照任务 #4：本地路线、两方案、`mock=0`、已完成。选择第二方案保存为作品 #9，数据库 `result_index=1`；左侧裁剪、撤销/重做及同裁剪对比通过，两张预览均为 292×413；保存生成独立编辑作品 #10。另验证亮度修改生成作品 #7，原作品保留。高清下载 295×413、6 寸排版下载 1795×1205，均为 JPEG、300 DPI。

验证了登录/会话、认证作品图片、风格预览到模板参数跳转、作品和任务列表、个人中心、订单创建 #3、明确标为 Mock 的支付状态更新以及真实电子交付。普通用户访问管理页被拒绝；隔离测试中临时使用管理员角色验证真实用户和模板列表及全部管理页面，随后恢复测试账号的普通用户角色。缺失后台接口的统计、审核、日志、工作人员制作操作及其他占位操作均明确标记“功能未完成，暂时 Mock”，未冒充真实业务完成。

前端 7 项 Node 测试、Vue 与独立 React 构建、后端 71 项测试及 Ruff 均通过；CI 补充 `npm test`。源码审阅发现的编辑器下载卸载问题已修复：取消信号传入下载请求，离开页面后不再触发延迟下载/分享。375px 断点下文档宽度与视口均为 375px，竖图为 `contain`。浏览器截图与结构化证据位于 `docs/verification/studentC/vue-2026-10-12/`。

本轮完成前端迁移和轮播修复；3.0 Pro 头像、多方案及模板效果的真实视觉验收仍受当日 30/30 调用预算限制，未重置或扩大预算。PR #11 保持草稿，等待组员针对 Vue 新提交复审。

### 2026-10-13 中国场景与 B/C 联调

新增六款中国成年人物参考，默认精选展示、学士服原库折叠；真实本地精修/换底与作品/编辑/下载已串联，透明图片编辑保留 Alpha，Mock 结果不能保存为正式作品。本地扩散已真实出图，但 CPU 内存压力和身份变化不能作为云端身份保持通过证据。最新后端 122 tests passed / 1 warning，Vue 7 tests 与生产构建通过，Ruff 与 pip check 通过。完整记录（含数据库隔离事故、恢复范围和保护回归）见 [B/C 联调说明](verification/studentC/bc-2026-10-12/README.md)。

凌晨头像请求结果未知，尚无成功出图验收；新主力头像、四方案、模板和细节选项仍待真实视觉验收。PR 保留草稿，仍需另一位组员对最新提交审阅。

### 2026-10-13 18:10：真实云端场景与任务恢复

修正 Qwen 3.0 的 API 路径并采用异步生成，云端编号在查询前保存。已真实生成蓝底头像 1 张、职业照 4 张、新中式细节写真 1 张，均 mock=false，已检查样张并验证选中方案保存与下载一致。职业照四张变化较小，不能当作四个明显不同风格；身份保持仅经人工观感检查。浏览器重新查询沿用同一云端编号，预算前后 8/30，不重复生成。后端 130 tests、Vue 7 tests、生产构建、Ruff、pip check 均通过。完整样张、记录、限制和截图见 [B/C 联调说明](verification/studentC/bc-2026-10-12/README.md)。

本段更新上一段“尚无成功出图”的历史状态。PR #11 保留草稿，仍需另一位组员对最新提交复审，未合并。
