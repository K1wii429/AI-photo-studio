# TokenDance 千问图像接入与验证

2026 年 12 月 16 日，北京时间。工作台默认使用 `qwen-image-2.1-pro`。登录后可在「生成设置」核对引擎和模型。选中证件照时使用本地合成，照片质量检测仍使用本地 MediaPipe 与 OpenCV。

## 查证记录

检索词包括 `TokenDance API 大模型 中转 qwen Token Dance 接口 文档`、`site:tokendance.space qwen-image 图像编辑 API gateway` 和 `TokenDance API docs Qwen image edit supported models base_url`。用网页搜索和 Firecrawl 查找官方资料。网页搜索打开快速入门只得到动态页面外壳，部分 Markdown 入口也未返回正文，于是从[官方文档索引](https://tokendance.space/llms.txt)定位原文，通过 Firecrawl 抓取多模态协议，用 curl 和 HTTPX 读取官方 Markdown、公开模型目录及接口响应。

| 依据 | 在项目中的使用 |
| --- | --- |
| [公开模型目录](https://tokendance.space/gateway/v1/models) | 当天列出 qwen-image-2.1-pro 和 qwen-image-2.1-turbo，两者均列出 DashScope 多模态及 OpenAI 图像生成协议。为人像编辑默认选 Pro，未做两款模型的盲评。 |
| [生图协议对照](https://tokendance.space/docs/image-protocol-compatibility.md)及[原生请求与响应示例](https://tokendance.space/docs/protocol-dashscope-multimodal-generation.md) | 保留现有图像消息格式、模板顺序和多图解析，使用网关的同步图像接口。编辑与文生图使用同一型号。 |
| [千问图像生成和编辑参数](https://help.aliyun.com/zh/model-studio/qwen-image-generation-and-editing-api-reference) | 同步操作能接收 Base64 参考图。后端直接提交用户授权的文件内容，无需给原图分配公开链接。 |
| [密钥管理](https://tokendance.space/docs/api-keys.md)和[开放平台](https://tokendance.space/docs/open-api.md) | 服务端使用独立凭据。用当前密钥接口验证认证状态，以本次调用的时间和耗时核对费用，账单金额按微元换算。 |
| [网关产物链接示例](https://tokendance.space/docs/async-webhook.md) | 文档展示网关资源地址格式。实际同步调用也返回这个资源路径，无需开启回调。取图不附凭据、不跟随重定向，保留大小及图片有效性检查。 |

服务地址固定为 `https://tokendance.space/gateway/alibaba/api/v1/services/aigc/multimodal-generation/generation`。不使用百炼的默认地域、密钥或回退模型。旧百炼任务需恢复原配置后查询，避免在新服务重复生成。

## 实际出图

用隔离数据库和临时账户在 FastAPI TestClient 中走注册、登录、上传、质检、创建单张写真任务和取图。输入是[公开职业照样片](../frontend/public/images/profile.webp)，[原文件](../frontend/public/images/professional.png)的 SHA-256 与[素材清单](../backend/template_manifest.json)中的 professional-ai-01.png 一致，[来源说明](../docs/成员C-模板素材清单.md)标明虚构成年人物。未使用个人上传照片。两次均关闭自动重试。

| 时间 | 验证结果 | 本次账单 |
| --- | --- | --- |
| 19:55:54 | 云端返回成功，项目原下载限制只接受百炼 OSS，拦截了词元跳动地址。第一次结果未保存。 | 0.25 元 |
| 19:57:11 | 加入网关资源路径检查后，任务为 done，mock 为 false。本地取得 1664 × 2496 PNG，整条任务约 30.1 秒，未登录取图返回 401。 | 0.25 元 |

本次共 0.50 元，不能据此推断后续单价。第一张生成失败于本地取图阶段，因此补上了取图失败和重复计费提示。第二张换成藏青色高领针织衫，背景变为黄昏海面，人物右侧出现暖色轮廓光。原始 PNG 仅保存在本机的 `backend/outputs/` 目录，工作台对比使用[网页样片](../frontend/public/images/qwen-coast.jpg)。预设文字记录在 [looks.js](../frontend/src/lib/looks.js) 的 coast 条目中，生成时另加服务端写真场景及保留身份指令。

[工作台对比](http://127.0.0.1:5173/studio?category=portrait&example=qwen)支持拖动和键盘方向键。「用同款描述」会带入可编辑文字，无需调用模型。首次窄屏查看发现主按钮需要滚动，调整图幅与说明后重新检查了 [1260 像素](screens/qwen-1260.jpg)、[390 像素](screens/qwen-390.jpg)和 [320 像素](screens/qwen-320.jpg)的布局，按钮均在弹窗内直接可见。

## 回归范围

- 后端 Ruff 通过，pytest 162 通过、4 跳过。新增 15 项 TokenDance 离线检查，覆盖密钥隔离、请求结构、下载限制、旧任务和认证。
- 前端 21 项单测、9 项浏览器测试通过，生产构建通过。Playwright 拦截接口验证显示、交互及路由，不产生生成费用。
- 实际付费验证仅覆盖 Pro 单张图像编辑。Turbo、多方案、双图模板及文生图未逐项进行付费验证。云端 VL 质检命令未接入词元跳动，工作台质检不依赖该命令。
