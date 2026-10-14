# 2026-10-12 B/C 后端集成验证

来源：从已拉取的 `origin/feature/B-local-imaging`（7770f612）移植本地图像处理、SD-Turbo Provider 和图像回归用例；没有合并 B 分支，也没有带入 B 对 C 功能的删除。

## 接口与兼容性

- `POST /api/ai/matting`、`/beautify`、`/replace-background` 返回 `{image_path,mock,processed_id}`。`processed_id` 是当前用户名下的派生 Photo ID。
- `POST /api/works/local` 接收 `{processed_id,title}`，仅能保存当前用户已经处理的图片，不接受任意图片路径或未经处理的原图。可接续既有作品编辑和下载接口。
- 每张派生图片登记资源所有权；未登录请求 401，其他账号 404。背景模板必须为已上架 `background` 类型，文件必须位于模板目录，拒绝上传目录、绝对路径、目录穿越和目录外符号链接目标。
- 保留 C 的 Windows MSVC DLL 预加载、Provider `check_quality(...,consent=...)` 契约、原图上云授权、TaskParams、证件照规格/300 DPI、任务场景生成和作品版本。
- B 的 rembg 会话缓存继续生效；保存的美颜/合成/抠图输出带 300 DPI。requirements-ml 复用 requirements-imaging，保留 Windows ONNX Runtime 版本约束。

## 执行证据

在 backend/.venv、临时 SQLite 和临时图片目录内运行：

```
.venv/Scripts/python.exe -m pytest -q
107 passed, 1 warning in 33.92s
.venv/Scripts/python.exe -m ruff check app tests scripts
All checks passed!
```

Starlette/httpx 的已有弃用提示为唯一 warning。没有跳过测试。真实 rembg 透明 PNG 测试验证 alpha 同时含透明背景和不透明人物；B 美颜测试验证亮度、对比度、磨皮带来实际像素变化，背景合成测试验证人物保持、底色、渐变、自定义背景和投影。

新增回归在修复前实际失败：缺少处理/保存 API 与 processed_id（9 失败）；SD 权重门槛、设备缓存、零 strength、去噪步数（4 失败）；保存后编辑时 local_operation 被 EditParams 拒绝（3 失败）；资源解析允许目录外符号链接目标（1 失败）。Windows 不允许创建实际符号链接，因此该用例模拟 Path.resolve 的规范化结果并使用真实文件。

## 真实扩散验收门槛

初次集成检测：rembg 可用且 u2net 权重已经存在于新 `.rembg/models` 布局；当时 torch/diffusers 不可用。后续根据继续开发授权完成 CPU 推理依赖安装、完整权重准备，以及 2026-10-13 的真实文生图和图生图验收。

扩散库或完整的本地权重缺失时 `mock_mode=True`；仅安装库不会误报真实引擎可用。载入使用 `local_files_only=True`，不会因网页选择本地路线自动下载数 GB 权重。模型路径需显式配置，应用不负责自动下载。

没有调用真实云 API、没有重置或增加云配额。首次集成未安装重依赖，后续获明确授权后启动以下真实运行环境准备。没有执行 Git 合并、提交或推送；模板目录、catalog/seeding、前端与无关未跟踪文件由其他负责人处理。

## F38 继续开发与运行环境准备

CPU 依赖已经安装并实际导入：torch 2.8.0+cpu（CUDA unavailable）、diffusers 0.35.2、transformers 4.57.1、accelerate 1.10.1、huggingface-hub 0.36.0。两个 AutoPipeline 类均可导入，`pip check` 无损坏依赖。requirements-ml 固定以上已测版本。

CPU PyTorch 来自官方 CPU index。全量 GET 曾实际返回 403，改用同一官方 URL 的有界 Range 下载，逐段核对 Content-Range/Content-Length，最终 619392861 字节与官方 index SHA256 `7631ef49fbd38d382909525b83696dc12a55d68492ade4ace3883c62b9fc140f` 一致后离线安装。其他 wheel 从 PyPI 官方 JSON 和 files.pythonhosted.org 获取并核验官方 SHA256。缓存、临时文件和模型都放在已忽略的 `backend/models/`，没有使用 C 盘保存大模型缓存。

模型来源与用途：[Stability AI SD-Turbo 官方模型卡](https://huggingface.co/stabilityai/sd-turbo)。课程研究验证使用固定 revision `b261bac6fd2cf515557d5d0707481eafa0485ec2`，只下载 model_index、scheduler/config、tokenizer 与 UNet/VAE/text_encoder 三份 FP32 safetensors，不下载 standalone checkpoint、`.bin` 或重复 fp16 版本。三份权重总计 5159966076 字节，均已完整下载并核验官方 LFS SHA256：

| 组件 | SHA256 |
| --- | --- |
| text_encoder | `67e013543d4fac905c882e2993d86a2d454ee69dc9e8f37c0c23d33a48959d15` |
| UNet | `438da6db739c8651ec4152341b8133d6896db452ea27afdb6b9b0344f0c40532` |
| VAE | `2aa1f43011b553a4cba7f37456465cdbd48aab7b54b9348b890e8058ea7683ec` |

已补齐生产内存控制：img2img 输入长边限制到 512，宽高按 VAE 的 8 像素要求对齐、尽量保留比例，例如 1024×1536 → 344×512；零 strength 保留原图像素。txt2img/img2img 使用 `from_pipe` 共享模型权重组件，并用串行锁避免共享 scheduler 的并发状态污染。实际张量存储复用和并发保护用例已通过；真实大模型验收也确认 UNet、VAE、text_encoder 为同一组件对象。

新增尺寸与组件共享回归经修复前失败、修复后通过。首次真实加载发现 Windows 中 Torch 与 Diffusers 的 ONNX Runtime 导入顺序导致 DLL 初始化失败；增加冷启动子进程回归复现后，让本地 Provider 在导入 Torch 前调用 C 的 MSVC 预加载，冷启动回归通过，随后真实推理成功。真实验收使用 `scripts.verify_member_b_diffusion`，连续文生图与图生图、不在两种模式间清理 cache，检查实际组件共享、图片像素变化、耗时和 RSS。

## 2026-10-13 真实 CPU 验收

命令：`.venv/Scripts/python.exe -m scripts.verify_member_b_diffusion --model models/sd-turbo --threads 8`。真实生产 Provider、离线模式、`mock=false`；同一进程连续执行，文生图 512×512、1 步耗时 31.185 秒，图生图 strength=0.5、2 个调度步/1 个有效去噪步耗时 24.715 秒。两张 PNG 均约 300 DPI、非空白；图生图与源图像素 RMS 差值 16.028。完整数值与输出 SHA256 见 [JSON 记录](2026-10-13-b-local-diffusion.json)。

产物位于已忽略的 `backend/outputs/memberB-diffusion-qa/text.png` 与 `img2img.png`。已目视检查：两张图片为白衬衫虚拟成年女性肖像，有清晰主体和背景；文生图顶部裁切头发，图生图脸部/衣物结构发生变化，未完全实现提示要求的暖光背景。因此本次证明真实推理可运行，不证明身份保真、提示完全遵循或可交付的证件照质量。

同一进程峰值 RSS 为 5,911,953,408 字节（约 5.51 GiB）；开始可用物理内存 1,963,687,936 字节，采样最低仅 8,536,064 字节，结束 159,330,304 字节。尽管共享权重且推理串行化，本机同时开浏览器/rembg 时仍有显著内存压力，未证明持续负载或多人并发稳定性。

可用于显式本地验证的配置为 `LOCAL_DIFFUSION_MODEL=E:/develop_self/aiCamera/backend/models/sd-turbo`、`LOCAL_DIFFUSION_DEVICE=cpu`。未写入生产 `.env`，未把默认路线改成本地；SD-Turbo 不承担身份保真保证。没有付费云调用或配额修改。

最终共享工作区验证：`pytest -q` 为 **120 passed, 1 warning in 67.74s**，无跳过；`ruff check app tests scripts` 全通过；`pip check` 为 `No broken requirements found`。120 包括同期主负责人加入的本地上传授权与透明编辑回归；上述唯一提示仍为 Starlette/httpx 弃用提示。
