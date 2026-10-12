# AI 照相馆：百炼接入与使用

本指南对应成员 C 的图像生成、编辑和照片质检功能。密钥只放在项目根目录的本地 `.env`，不要放进前端代码、Git 提交、截图或聊天。

## 第一次接入

1. 打开[百炼控制台](https://bailian.console.aliyun.com/)，用阿里云账号登录，进入顶部“模型”。确认右上角地域为“华北 2（北京）”，业务空间与创建密钥时一致。
2. 在左侧进入“API Key”。若还没有密钥，点“创建 API-KEY”，选归属账号和业务空间。若密钥已泄露，在原密钥行点“重置”；新密钥只会显示一次，立即保存在本机。重置后旧密钥失效。
3. 项目根目录的 `.env` 写入以下两项，第一项等号后填自己的新密钥。第二项使用同一业务空间的北京 API Host 加 `/api/v1`，**不要**填页面展示的 `/compatible-mode/v1`，项目调用的是 DashScope 多模态接口。

```dotenv
DASHSCOPE_API_KEY=<新密钥>
DASHSCOPE_BASE_URL=https://<工作空间ID>.cn-beijing.maas.aliyuncs.com/api/v1
```

如果更换地域，密钥和域名要一起更换。`.env` 已被 `.gitignore` 排除；保存后重启后端进程，配置才会重新加载。密钥页面的“描述”可以写“AI照相馆”，便于以后识别和轮换。

## 启动与测试

在 PowerShell 中执行：

```powershell
cd E:\develop_self\aiCamera\backend
.\.venv\Scripts\python.exe -m app.providers.cloud_demo quality --image tests/fixtures/astronaut.jpg --consent
.\.venv\Scripts\python.exe -m app.providers.cloud_demo text --prompt "简洁明亮的职业人像摄影棚背景，不包含人物"
.\.venv\Scripts\python.exe -m app.providers.cloud_demo edit --image tests/fixtures/astronaut.jpg --consent --prompt "穿深色商务服装，尽量保持人物五官和年龄"
```

命令输出中的 `mock=false` 表示真实云端调用；`edit` 命令还会输出实际调用成功的模型。上面的 astronaut 图是仓库内公开测试素材。若改用真人照片，须先取得本人授权再上传。输出图片保存在 `backend/outputs/`，不提交到 Git。

## 目前模型状态

- `qwen3-vl-plus`：真实质检已成功。
- `qwen-image-2.0`：真实文生图和图像编辑已成功。
- `qwen-image-edit-plus`：北京控制台能找到模型，显示免费额度，现有密钥权限为“全部”，但该模型别名和两个明确版本号的真实请求均返回 `Model not exist`。通过[官方只读模型授权接口](https://help.aliyun.com/zh/model-studio/list-model-permissions)查询当前业务空间时，Edit Plus 在 `AUTHORIZED` 与 `AUTHORIZABLE` 范围都返回 0 项；同一接口可列出 `qwen-image-2.0`。这说明控制台可见不等于当前空间可调用，具体服务端原因仍待百炼确认。项目仅在“模型不存在”错误时回退到 `qwen-image-2.0`；其他错误不会自动换模型。如需向百炼支持排查，应提供**不含密钥**的地域、业务空间、模型名、时间和请求 ID。

回退后的职业照已经能生成，但公开 astronaut 样本的人物年龄观感发生了明显变化。因此目前只能确认“能出图”，不能确认“保持人物身份”已经达标。测试时可在控制台“模型监控”查看调用次数，在“费用用量”查看账单；项目还用 `CLOUD_DAILY_LIMIT` 限制每日尝试数量。

参考：[官方 API Key 文档](https://help.aliyun.com/zh/model-studio/get-api-key)、[图像编辑 API](https://docs.bailian.console.aliyun.com/zh/model-studio/qwen-image-edit-api)、[模型权限](https://help.aliyun.com/zh/model-studio/permission-management-overview)。


2026-10-12：用户已批准将编辑主力及验收要求更新为 `qwen-image-3.0-pro`，本机配置已同步。旧 Edit Plus 故障为历史记录。3.0 Pro 职业照、写真已真实出图；头像、多方案因每日 30 次计数达到上限尚未实测。详见《成员C-完成与验收》。
