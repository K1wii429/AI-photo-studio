# Qwen 3.0 可恢复生成任务

依据官方 Qwen Image Generation and Editing API Reference（2026-10-10 更新），3.0 使用 `/services/aigc/image-generation/generation`，支持 `X-DashScope-Async: enable`；接收 task_id 后 GET `/tasks/{task_id}` 查询，结果保留 24 小时。现有旧接口同步调用出现 ReadTimeout，控制台仍计成功，不能用本地失败推断未计费。

1. 先添加接口路径、提交一次/多次查询、接收编号后查询失败仍保留编号、重试只查询且不再次扣预算的回归。
2. 只为 qwen-image-3.0 系列采用异步接口；旧图像模型及 VL 保留原调用协议。预算仅在 POST 提交时预留；GET 查询不预留，不自动重新 POST。
3. 云端编号、模型及地域地址由服务器写入任务内部 params；外部 TaskParams 禁止该字段。编号在首次 GET 前提交数据库；重启后的人工重新查询沿用编号。明确云端 FAILED 才允许创建新任务，未知/查询中断继续查原编号。
4. 查询总体期限和单次网络超时均有限；PENDING/RUNNING、SUCCEEDED、FAILED/CANCELED、UNKNOWN 分别处理。响应不向用户泄露 SDK 原始错误或签名 URL。
5. 完成全量测试、页面失败提示与重新查询验证后，在原每日预算内继续头像、职业照四方案、新中式细节的真实视觉验收。先前两次同步调用不能代替有本地图片的验收。PR 继续等待组员审阅。

来源：https://help.aliyun.com/en/model-studio/qwen-image-generation-and-editing-api-reference
