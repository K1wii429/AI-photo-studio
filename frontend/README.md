# AI 照相馆正式前端

当前入口为 `src/production-main.js`，使用 Vue 3 + Vue Router + Vite。React 参考版独立存放于 `../prototypes/react-reference/`。

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

开发地址 `http://127.0.0.1:5173/`。Vite 将 `/api`、`/files` 代理到 `http://127.0.0.1:8000`，隔离环境可通过 `API_PROXY_TARGET` 改目标。后端安装、CPU 人脸模型准备和启动见根 README；模型不可用时工作台显示准备提示并阻止生成。

生产构建运行 `npm run build`，输出 `dist/`。静态部署需将页面路由回退至 `index.html`，同时保留 `/api` 和 `/files` 代理。

## 已集成

登录/注册/头像/资料和制作偏好、模板、相机实时引导/倒计时/重拍确认、上传/质检/裁剪、任务创建/查询/重试、结果选择、作品管理、编辑预览和版本保存、下载、订单和管理页面。各成员能力以服务端及其验收记录为准。

私有图片通过 Bearer 鉴权读取。账号切换会中止旧请求并清除私有状态。证件照固定本地路线；其他路线以服务端 `mock` 标记为准。未配置真实引擎时明确显示“功能未完成，暂时 Mock”。页面完整不代表真实云端/扩散模型、支付和运营后台全部完成。

## 检查入口

`npm test` 运行单元测试，`npm run build` 生成生产包。相机模拟检查见 [e2e/README.md](e2e/README.md)，不操作真实相机。本次 21 项单测、9 项浏览器测试和生产构建通过，详见[接入验证](../research/tokendance.md)。早期版本见[成员1验收](../docs/学生1-完成与验收.md)。

## 影像与动效改版

[设计规范](../DESIGN.md) · [运行、截图与联调记录](../research/README.md) · [演示录像](../research/studio-demo.mp4)

首页支持缩略图选片、左右方向键和触屏滑动，手动选择后暂停。风格探索页点击样片右上方的对比按钮，可跨分类选择第二张。光影实验室把光线设置写入工作台的可编辑风格描述，不会自动提交任务。当前端内置的文字预设和服务器参考模板同时可用时，最后一次选择生效。

新增浏览器检查见 [studio-design.spec.js](e2e/studio-design.spec.js)。启动开发服务后，使用已安装的 Chromium 或按 [相机测试说明](e2e/README.md) 指定 Chrome 路径，执行 `npx playwright test e2e --workers=2 --output=../output/playwright/design`。
