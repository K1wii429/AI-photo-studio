# 证件照服装参考与真实换装实施计划

**Goal:** 证件照专页展示专属服装参考，并用千问真实换装后输出标准尺寸证件照。

**Architecture:** 保留原衣沿用本地链路；换装走受控服装枚举、现有千问 Provider，再复用本地质检、裁剪、抠图及合成。前端只传枚举与云端授权，不接受任意服务端文件路径。

**Tech Stack:** Vue 3、Vite、FastAPI、Pydantic、Pillow、现有百炼 Provider。

## Task 1：后端契约与处理

- [ ] 在 `backend/app/schemas.py` 给 `TaskParams` 增加服装枚举。
- [ ] 在 `backend/app/api/ai.py` 按服装选择本地或云端并校验授权/真实引擎。
- [ ] 在 `backend/app/services/studio_generation.py` 仅对允许的参考素材调用 `provider.edit_image`，编辑结果复检后进入现有证件照处理链。
- [ ] 在 `backend/tests/test_studio_tasks.py` 验证原衣不调用云端、换装走云端与失败路径。

## Task 2：证件照页面

- [ ] 在 `frontend/src/pages/creation/IdPhotoPage.vue` 展示服装参考与当前选择，并区分本地/云端授权及结果说明。
- [ ] 服装卡仅使用证件照页的现有受控参考图；规格与底色仍独立选择。
- [ ] 用浏览器检查桌面和手机页面、按钮与参考图加载。

## Task 3：验收

- [ ] 运行后端相关测试、前端测试与构建，检查 `git diff --check`。
- [ ] 若云端额度与服务允许，使用非用户私照进行一次真实出图，并明确记录成败和结果限制。
