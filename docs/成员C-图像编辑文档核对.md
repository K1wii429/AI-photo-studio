# 千问图像编辑指南与成员C实现核对

2026-10-11，直接在浏览器读取用户指定的[千问图像编辑指南](https://docs.bailian.console.aliyun.com/zh/model-studio/qwen-image-edit-guide)正文，并核对现有Provider。网页内容是技术参考，不构成更换默认模型或开通付费服务的授权。

## 当前指南要点

- 当前快速开始示例使用 `qwen-image-3.0-pro`；选型建议还包括 `qwen-image-2.1-pro`、`qwen-image-2.1-turbo` 和 `qwen-image-3.0`。不同地域支持情况仍需控制台验证。示例变化不能证明旧Edit Plus已经下线。
- 北京业务空间接口根地址为 `https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1`，实际请求为多模态生成接口；密钥和地域应匹配。
- 单轮messages中的role为user，content同时含图片与一条编辑指令。提示词中的图1、图2编号按图片数组顺序确定。3.0系列支持1–3张输入图，2.1系列支持1–10张；本项目目前仅传入本人图与一个模板图。
- Base64输入格式为 `data:{mime_type};base64,{data}`，单图不得超过10MB；指南建议宽高384–3072像素。
- n最多6且影响费用，项目要求仍限制1–4；prompt_extend适合简单提示词，详细指令可关闭。seed有助于稳定但不能作为身份保持保证。
- 输出为临时URL，需及时下载保存。合法OSS域名包含 `dashscope-{标识}.oss-accelerate.aliyuncs.com` 与 `dashscope-{标识}.oss-cn-{地域}.aliyuncs.com`，标识示例包含字母。不能将所有阿里云OSS主机无条件放行。

## 对照当前代码

请求路径、Bearer认证、Base64输入、n=1–4及关闭智能提示词改写与当前详细提示词策略一致，不需要改造成多轮对话。

`backend/app/providers/dashscope.py` 已将原人物图放在图1，模板放在图2。但场景指令只写“保持原人物身份”，尚未显式规定图2只提供服装/环境/光影、不得替换人物身份。可明确图片职责并做单图与双图对照；这只是改进方向，未经真实视觉验收不能称为已解决年龄漂移。

`backend/app/providers/cloud_client.py` 当前加速域名正则只允许数字标识，且缺少上述地域OSS格式，可能拒绝合法返回地址。应补上严格格式测试，保留HTTPS、端口、用户信息、跳转与大小限制，不能直接放开任意OSS域名。

指定Edit Plus仍保留为项目约定模型；如需尝试新版模型，已有服务端模型配置可调整，但必须核对当前业务空间可调用权限、费用预算并另做真实身份保持验收。官方能力示例与本项目实际生成质量是两种证据，不能互相替代。

## 接下来需要的证据

1. 合法字母标识与地域OSS下载地址通过，伪造域名、非HTTPS及非443端口仍拒绝。
2. 模板请求明确图1为身份来源、图2仅为风格来源，原图单图编辑不受影响。
3. 同一合成人像使用可调用模型做单图/模板对照，逐张检视年龄、五官、服装和场景；实际模型名称与结果记录一致。
4. 保留指定Edit Plus失败记录，不能以新版模型成功自动关闭原验收项。

## 2026-10-12落地修改

已补齐字母标识的加速OSS域名与地域OSS域名，并将此前过宽的dashscope-result后缀检查收紧为同样的OSS格式。伪造后缀、非HTTPS、用户信息及非443端口仍拒绝。新测试在旧代码上4项失败，修复后后端66项全部通过，Ruff通过。

模板请求已明确图1是唯一身份来源、图2仅提供服装/环境/光影，不得采用图2人物面部或身份；单图指令保持原样。原图与模板数组顺序也有专门契约测试。真实视觉效果仍需要检查，测试中的请求内容不能替代身份保持验收。

本地抠图验收脚本现在默认使用两张已交接模板素材（18张规格/底色输出），额外样本可选；Windows已存在alpha文件时使用替换而非rename，不再在第二次运行报FileExistsError。默认运行及含额外样本的连续两次运行均成功，最新27张输出证据为2026-10-12-matting.json。

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.verify_member_c_matting
.\.venv\Scripts\python.exe -m scripts.verify_member_c_matting --extra-image ../frontend_prototype/public/images/hero-reference.png
```


## 2026-10-12 用户批准的模型修订

用户明确选择采用 `qwen-image-3.0-pro` 并更新模型要求。只读模型列表返回 HTTP 200、175 项，包含 3.0 Pro，不包含旧 Edit Plus（见 `verification/studentC/2026-10-12-model-list-audit.json`）。代码默认值、配置示例、本机配置与实施方案已同步。旧模型失败记录用于追溯，不再作为新要求的完成门槛。回退仍仅发生于模型不存在错误，若发生必须记录实际模型，不能计作 3.0 Pro 验收。每日预算保持 30。
