# 完整 Vue 视觉与功能迁移

用户已明确要求完整视觉移植到 Vue，并修复两套首页轮播及后两张图片构图。

范围：保留暗色摄影视觉、1700px 版心、玻璃导航和全部现有页面行为；恢复 frontend 的 Vue/Vite 生产入口。React 独立保留在 prototypes/react-reference。不得用嵌入 React 或截图替代 Vue 页面。

1. 根任务：共享鉴权请求、session、图片 blob、导航与路由；复用现有 CSS；首页轮播状态与完整构图；Vue/Vite 配置与 React 隔离。
2. 创作域：Studio、TaskList、Task、Editor 原生 Vue；真实上传/质检、授权、任务、多结果保存、编辑历史、同裁剪对比、下载分享。没有接口的操作标 Mock。
3. 用户域：Styles、Works、Orders、OrderDetail、Profile、Login 原生 Vue，保留 API 和所有权错误。
4. 管理域：Admin、Staff 原生 Vue，服务端角色决定权限；真实模板和用户 API，其余明确 Mock。
5. 验证：首页自动/手动轮播与卸载清理，三图桌面/窄屏构图；构建及现有测试；隔离浏览器验证页面及成员 C 本地非 Mock 闭环，无额外云端生成。
6. 更新技术方案、验收记录及 PR Request Changes 响应。等待组员复审；云端预算受限的视觉验收保持未完成。

共享契约：frontend/src/live/api.js 导出 request(path,{method,body,signal,blob})、session（loggedIn,user,ready）、refreshSession/login/logout、useRemote(pathGetter)，及 saveDownload(id,kind)。共享组件 live/PrivateImage.vue、live/MockNotice.vue、live/ErrorNotice.vue。各域只编辑自己的页面目录；根任务负责入口和配置。
