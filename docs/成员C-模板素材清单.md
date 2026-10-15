# 成员 C 模板素材清单

## 当前版本：2026-10-15

当前公开图库为六类各 5 张，共 30 张，均含男女参考；儿童照独立分类，证件照在图库展示并进入独立制作页。新增 17 张中国人物参考，12 张旧参考下架但保留验收文件。新版交接包为 `backend/template_assets/memberC-reference-images-v3.zip`；原 v1、v2 包经逐张哈希核验后已被 v3 完整替代并删除。详情见[当前素材审计与交接说明](风格参考素材审计-2026-10-15.md)。

以下内容保留为历史生成及验收记录；其中数量、前台展示方式和旧压缩包路径不代表当前版本。

## 2026-10-12 中国场景补充

新增六张内置 imagegen 生成的虚构中国成年人物参考：都市职场灰调西装、银杏校园毕业纪念、新中式园林清风、城市梧桐街拍、窗边胶片暖光、清透蓝底头像。原图均为 1024×1536；文件、提示要求与 SHA-256 已登记在 manifest，完整生图提示词见 [提示词清单](design/chinese-style-prompts.json)。参考图用于服装、构图、光线和环境，生成时仍保留上传者的身份特征，不要求上传者改变民族或性别。

目前共有 21 张合格原图。前台默认优先展示六种中国场景；原有 15 张参考素材通过“查看更多参考素材”访问，保持原 ID 与管理员上下架状态。学士服数量用于满足文档“10 张以上”的素材要求，不表示用户必须逐张选择。新中式属于可选写真方向，整体页面仍沿用已确认的暗色摄影与玻璃质感。

新版交接包位于本机 `backend/template_assets/memberC-reference-images-v2.zip`，含 manifest 中全部 21 张原图，大小 30,959,962 字节，SHA-256：`49449908ec4d476c93ad4c458f9e033134d35fca298ff94f08c664abfc213c40`。原图与 ZIP 继续按仓库约定放在 Git 忽略目录；其他电脑需要取得该包，解压后运行导入脚本。以下为原先十五张素材的来源记录，旧包仍保留。

2026-10-10 实际取得并逐张检查 **13 张不同的单人学士服参考照**：1 张来自 Pexels，12 张由北京百炼 `qwen-image-2.0` 文生图生成；另有 1 张职业照和 1 张自然写真参考图由内置 imagegen 生成。生成图片以独立结果保存；同一图片的裁剪或调色没有重复计数。完整文件哈希、模板名称与导入参数见 [`backend/template_manifest.json`](../backend/template_manifest.json)。原图保存在本机 Git 忽略的 `backend/template_assets/`；Git 中的联系图与缩略图仅供审核。

| 本地文件 | 来源与用途 | 人工核查 | 权利说明 |
|---|---|---|---|
| `graduation-8093015.jpg` | [Pexels 图片页](https://www.pexels.com/photo/portrait-of-a-girl-in-graduation-gown-8093015/)，olia danilevich；学士服真实摄影参考 | 3890×5835，单人、学士帽与学士服；SHA-256 见清单 | [Pexels 许可](https://www.pexels.com/license/)；不把原人物说成项目生成成果 |
| `graduation-ai-01-1.png` | 百炼 `qwen-image-2.0`，第 1 批第 1 张；蓝色学士服与校园 | 768×1152，单人正面半身、双肩完整 | AI 虚构人物；按[百炼服务协议](https://terms.alicdn.com/legal-agreement/terms/common_platform_service/20230728213935489/20230728213935489.html)作项目参考 |
| `graduation-ai-01-2.png` | 同上，第 1 批第 2 张 | 768×1152，单人女性、帽穗可见 | 同上 |
| `graduation-ai-01-3.png` | 同上，第 1 批第 3 张 | 768×1152，单人男性、正面清晰 | 同上 |
| `graduation-ai-01-4.png` | 同上，第 1 批第 4 张 | 768×1152，单人男性、肩部完整 | 同上 |
| `graduation-ai-02-1.png` | 百炼 `qwen-image-2.0`，第 2 批第 1 张；黑袍红披肩与校园走廊 | 768×1152，单人、服装完整 | AI 虚构人物；按百炼服务协议作项目参考 |
| `graduation-ai-02-2.png` | 同上，第 2 批第 2 张 | 768×1152，单人、脸部清晰 | 同上 |
| `graduation-ai-02-3.png` | 同上，第 2 批第 3 张 | 768×1152，单人、帽穗可见 | 同上 |
| `graduation-ai-02-4.png` | 同上，第 2 批第 4 张 | 768×1152，单人、双肩完整 | 同上 |
| `graduation-ai-04-1.png` | 百炼 `qwen-image-2.0`，第 4 批第 1 张；黑袍蓝披肩与校园 | 768×1152，单人女性、正面半身 | AI 虚构人物；按百炼服务协议作项目参考 |
| `graduation-ai-04-2.png` | 同上，第 4 批第 2 张 | 768×1152，单人女性、服装清晰 | 同上 |
| `graduation-ai-04-3.png` | 同上，第 4 批第 3 张 | 768×1152，单人女性、脸部无遮挡 | 同上 |
| `graduation-ai-04-4.png` | 同上，第 4 批第 4 张 | 768×1152，单人女性、双肩完整 | 同上 |
| `professional-ai-01.png` | 内置 imagegen；深色西装、灰色摄影棚职业照风格 | 1024×1536，虚构成年男性，单人正面半身；[审核缩略图](verification/studentC/professional-ai-01-preview.jpg) | AI 生成，仅作项目风格参考 |
| `portrait-ai-01.png` | 内置 imagegen；花园暖光自然写真风格 | 1024×1536，虚构成年女性，单人正面半身；[审核缩略图](verification/studentC/portrait-ai-01-preview.jpg) | AI 生成，仅作项目风格参考 |

缩略联系图：[蓝色学士服 4 张](verification/studentC/graduation-contact-01.jpg)、[黑袍红披肩 4 张](verification/studentC/graduation-contact-02.jpg)、[黑袍蓝披肩 4 张](verification/studentC/graduation-contact-04.jpg)。它们对应 12 个不同的 PNG 文件；SHA-256 均不相同。第 3 批 4 张出现多人或拼图，**未计数、未写入 manifest、未导入模板表**。

生成提示词概要：真实摄影风格、虚构的成年毕业生、单人正面半身、学士服和学士帽、校园背景、无遮挡；各批分别指定蓝袍、黑袍红披肩、黑袍蓝披肩。生成时设置 `n=4`、`size=768*1152`、`watermark=false`。这些参考图只用于服装与场景风格，不能当作真人肖像授权或身份保持的证据；产品界面将模板命名为“AI 学士服参考”。

职业照最终生成提示词：`Use case: photorealistic-natural; fictional adult professional, single person, chest-up, charcoal business suit, neutral gray studio, soft light, no collage/text/watermark`。写真最终生成提示词：`Use case: photorealistic-natural; fictional adult woman, single person, waist-up, cream blouse, softly blurred botanical garden, warm natural light, no collage/text/watermark`。均使用内置 imagegen 工具，原图已复制到本机模板目录。

在 `backend/` 中运行 `python -m scripts.seed_member_c_templates`，脚本会验证 manifest 中每张图片的 SHA-256、格式和尺寸并导入当前配置的数据库。实跑首次导入学士服 13 张，第二次导入 0 张，新增职业照/写真后又导入 2 张；不会重新上架管理员已下架的模板。因原图不随 Git 提交，其他电脑运行导入前需先取得这 15 张原图并放到相同目录。

为交接另在本机生成 `backend/template_assets/memberC-reference-images.zip`，仅含 manifest 中的 15 张合格原图，不含第 3 批不合格图片；已核对压缩包内成员及逐张 SHA-256。ZIP 大小 18,460,443 字节，SHA-256：`367c1a7cc1dfab0276e494ac17ef9ab7b8cdb3e485a0c5eb9df2fbd304ba52b4`。其他电脑可将 ZIP 解压到 `backend/template_assets/` 再运行导入命令。ZIP 位于 Git 忽略目录，未推送到仓库。

模板图片数量已满足“10 张以上学士服照片，并有职业照与写真参考图”的素材要求，**仍待真实身份保持效果验收**。素材完成不代表毕业照或职业照生成效果已通过。
