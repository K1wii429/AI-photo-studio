# AI 照相馆 · 设计依据与验收

[TokenDance 千问接入及真实出图验收](tokendance.md)记录了后续云端配置、费用和工作台样片对比。

2026 年 12 月 16 日，在 macOS 的 Chrome 中核对 Vue 正式入口。原始仓库 [K1wii429/AI-photo-studio](https://github.com/K1wii429/AI-photo-studio/tree/7d229cc66533e6c35cd22b738fa5525070f9d519)，改动分支 `feature/studio-glass`。

**[27 秒浏览器操作录像](studio-demo.mp4)** 展示换片、进入风格库、两张样片并排预览、调光与带入工作台。画面上的白点标注指针。录制后微调了亮色样片衬底和横屏菜单，静态图以最终页为准。

| 页面 | 基线 | 新版 |
| --- | --- | --- |
| 首页 1440 × 900 | [原版](screens/before.jpg) | [首屏](screens/home.jpg) · [完整页面](screens/home-full.jpg) · [亮背景](screens/garden.jpg) |
| 首页 390 × 844 | [原版](screens/before-mobile.jpg) | [首屏](screens/home-mobile.jpg) · [完整页面](screens/home-portrait.jpg) |
| 风格探索 | [空模板库](screens/before-styles.jpg) | [预设库](screens/styles.jpg) · [对比样片](screens/compare.jpg) |
| 工作台 | [原版](screens/before-studio.jpg) | [全部预设](screens/studio.jpg) · [选中样片](screens/studio-look.jpg) |
| 其他入口 |  | [实验室](screens/lab.jpg) · [登录](screens/login.jpg) · [私人空间](screens/works.jpg) |

## 从最新成果到界面

1. **把布光参数变成可编辑的摄影语言。** [LiveLight 项目页](https://living-lighting.github.io/)展示可拖动的三维点光源、强度和颜色控制。[2026 年 8 月的论文](https://arxiv.org/abs/2608.01771)描述了深度相关照度条件与视频扩散推理。这套交互适合向用户解释侧光和顶光。当前项目没有深度、法线和实时重照明接口，因此先在浏览器用径向光和滤色混合做二维样片预览。光源位置映射为九个方向，强度映射为三档用语，零强度去掉补光描述。最终照片由选定引擎决定。实测向右上拖动月蓝灯，工作台出现「从画面右上方加入柔和的月蓝色补光」。
2. **先比较，再生成。** [Google Photos 的 Moods 与 Remix](https://blog.google/products-and-platforms/products/photos/google-photos-updates/)将调色和场景变换分开。这里明确标出文字预设和服务端参考模板。即使服务端返回空列表，也能以八张本地样片选场景、跨分类对比和编辑提示。对比操作不会发起模型请求。
3. **让玻璃帮助观察。** [Apple WWDC25 官方转录](https://developer.apple.com/videos/play/wwdc2025/219/?time=784)建议把玻璃集中到浮动导航层。首屏导航、次按钮采用局部模糊与跟随反光，照片和精修画布保持清晰。主要页面用 Vue Router 的 `view-transition` 选项。精修采用 [Lightroom 的按住看原图手势](https://helpx.adobe.com/lightroom/mobile/get-started/gesture-controls-in-lightroom-for-mobile.html)，加上相同裁剪、相同缩放和可拖动分界，松开还原当前编辑状态。
4. **拍摄时给一条最紧要的建议。** [Pixel Camera Coach](https://blog.google/products-and-platforms/devices/pixel/how-to-use-camera-coach/)将构图指导分解到取景过程。当前相机复用本机检测结果，突出第一条建议并保留完整问题列表，只有检测通过才点亮实线取景框。拍摄仍由用户触发。

### 下一项值得验证的创新

把同一组光源输入交给真正的重照明后端。先用经过授权的固定测试照片比较左右侧光、顶光及零强度。保持其他参数相同，检查双侧脸颊亮度关系是否按光源反转、眼睛和发丝是否保真，同时测首帧延时与显存占用。只有实际输出与控制方向一致时，再把「样片模拟」升级为本人照片预览。当前未安装 LiveLight 或相关推理权重。

## 前端改版阶段的复测和边界

以下记录来自接入 TokenDance 前的本地模拟测试。最新的云端实测、回归范围和测试数量见[千问验证记录](tokendance.md)。

- [前端单测](checks/unit.txt) 21 项通过。[生产构建](checks/build.txt)通过，入口脚本 gzip 后 53.75 kB。前端未增加运行依赖。[浏览器测试](checks/browser.txt) 7 项通过，覆盖焦点、样片跳转、登录回跳、双片比较、预设和模板切换、调光、窄屏菜单及三项合成相机测试。
- [后端单测](checks/backend.txt) 147 通过，4 跳过，Ruff 通过。跳过项依赖可选抠图、Windows 运行时或 PyTorch。测试库提示一项 Starlette 依赖弃用警告。
- [桌面接口记录](checks/run.json)和[手机接口记录](checks/mobile-run.json)使用隔离 SQLite、临时账号和仓库的 `astronaut.jpg`，每次只向本机服务请求。真实注册、登录、[质检](checks/02-quality.jpg)、裁剪、提交、保存、[精修](checks/06-adjust.jpg)、[手机精修](checks/mobile-06-adjust.jpg)和[新旧版本](checks/08-versions.jpg)走通。检测 478 个关键点，写真裁剪为 600 × 800。两次高清下载与各自的服务端新版本 SHA-256 均为 `8ce05759eb11fb737a76bcdc2a8c08d4a08c388588be56e71e4d8c05ded9de54`。
- [生成环节](checks/04-mock-results.jpg)为原有 local Mock，两个方案同图。未配置云端密钥，未安装真实扩散与抠图模型。空库的 `/api/templates` 返回 `[]`，仓库未包含原始 21 张模板文件。服务端模板切换使用隔离的接口夹具验证。触控和窄屏用 Chrome 模拟，未测试物理摄像头、实体手机及 Safari。
- [错误分支](checks/reject.json)中，非图片、损坏图片、96 × 96 小图均未上传。未授权时质检按钮禁用。[无人脸样本](checks/12-no-face.jpg)未创建生成任务。未保存编辑时不能下载新版本。
- 首轮 320 × 640 出现轮播底部裁切，横屏菜单最末项不可达。收紧短屏间距并切换双列菜单，复测 [320 × 568](screens/final-narrow.jpg) 和 [768 × 390](screens/final-landscape.jpg)。缩略图方向键同步焦点与当前项。登录前只传递公开预设，登录后要重新选取照片。修复新账号偏好覆盖写真规格及离开任务、编辑页时请求未定义 ID 的问题。
- [首屏对比度抽样](checks/contrast.txt)在 1440 × 900、五张静止样片上进行。暂时隐藏前景文字，按原 CSS 文字颜色与背景中心带每 2 像素的相对亮度估算，表内为各区最低比值。亮色样片局部加深后，日落英文标识由约 2.3 提升至 4.6，毕业样片说明文字由 2.7 提升至 5.2。采样仅覆盖所列静态区域。

## 来源与操作记录

- [摄影产品和视频逐字稿笔记](product-references.md)包含检索词、原文链接、时间点和未确认事项。新增检索词为 `portrait relighting 2026 interactive light control`、`site:developer.chrome.com same document view transition SPA`、`MDN backdrop-filter dialog`。使用 Web 搜索打开原始项目、论文和技术页。Firecrawl 初次缺少目标参数，补齐后取得 Apple 原站章节及转录。未将仓库或用户影像发给外部抓取服务。
- [Chrome 原生页面转场](https://developer.chrome.com/docs/web-platform/view-transitions/same-document)用于主要入口的快照切换，[MDN 背景滤镜](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/backdrop-filter)用于玻璃表面，[指针捕获](https://developer.mozilla.org/en-US/docs/Web/API/Element/setPointerCapture)用于跨出光源或拖柄边界时持续跟踪。实测减弱动效时主导航切换无动画。保留了项目弹窗的键盘焦点与 Esc 逻辑。
- 常规 Git 下载最初遇到 HTTP/2 错误。先用已授权 GitHub CLI 获取快照，逐项核对 Git tree 和提交对象，连接恢复后用 Git 补齐完整历史和远端分支。验收时 `git fsck --full` 通过，仓库非浅克隆。开发期间登录页一次动态加载失败，修复样式闭合后重新执行构建和浏览器检查。联调代理初次未正确转发 multipart，改用浏览器直接向本机隔离服务提交后完成复测。
- [首图与样片来源](assets.md)记录了图像规格和提示词。[设计规则](../DESIGN.md)记录了组件取舍。

## 本机启动

先按[项目说明](../README.md)安装依赖并准备人脸模型。在项目根目录打开两个终端。以下命令演示本地路线，会临时禁用两个云端服务。使用 TokenDance 时请按项目说明启动后端。

```sh
cd backend
TOKENDANCE_API_KEY='' DASHSCOPE_API_KEY='' AI_DEFAULT_ROUTE=local HF_HUB_OFFLINE=1 .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```sh
cd frontend
npm run dev -- --host 127.0.0.1
```

打开 [本机首页](http://127.0.0.1:5173/)。前端开发服务运行期间，可在 `frontend` 目录执行以下检查。

```sh
npm test
npm run build
PLAYWRIGHT_CHROMIUM_EXECUTABLE='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' npx playwright test e2e --workers=2 --output=../output/playwright/design
```
