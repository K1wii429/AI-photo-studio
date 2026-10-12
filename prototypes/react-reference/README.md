# React 独立参考版

生产前端已恢复为仓库 `frontend/` 中的原生 Vue 3。此目录保留 React 页面，供视觉对照和独立预览，不被生产 Vue 入口引用。

```powershell
cd prototypes/react-reference
npm install
npm run dev
```

默认地址 http://127.0.0.1:5176/，接口代理到本机 8000。公共照片和视频直接复用 `frontend/public/`，不重复存储。`npm run build` 可独立构建。

首页与 Vue 版均支持每 6 秒自动轮播、手动选择、轮播控件悬停和键盘聚焦暂停、页面隐藏暂停，以及减少动态效果设置。后两张竖图使用完整构图，模糊背景填充周围空间。
