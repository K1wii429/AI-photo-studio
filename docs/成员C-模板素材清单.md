# 成员 C 模板素材清单

需求：至少 10 张不同的学士服毕业照照片，以及职业照、写真参考图。这里只统计已实际下载并检查的原始照片；同一照片的裁剪和变体不重复计数。图片文件放在本地 `backend/template_assets/`，Git 忽略该目录。

| 序号 | 本地文件 | 来源与作者 | 图像核查 | 许可 | 状态 |
|---|---|---|---|---|---|
| 1 | `graduation-8093015.jpg` | [Pexels 图片页](https://www.pexels.com/photo/portrait-of-a-girl-in-graduation-gown-8093015/)，olia danilevich | JPEG，3890×5835，2,178,158 字节；SHA-256 `1c97776f2937fcf8b0455ce8de040d1715ea02d1aaa788bf2f3ce1ea9e2ae6ac`；人工查看确有学士帽、学士服 | [Pexels 许可](https://www.pexels.com/license/) | 已取得，未导入模板表 |

在本地取得图片后，从 `backend/` 运行 `python -m scripts.seed_member_c_templates`，脚本会按 `template_manifest.json` 校验文件并将新参考图导入当前配置的数据库。重复运行不复制模板，也不会重新上架管理员已下架的模板。当前清单仅有 1 张，导入后仍不满足 10 张要求。

待补：至少 9 张不同学士服照片，以及职业照和写真参考图。下载时记录作者、图片页、许可、文件校验值，并检查人物和服装是否适合作为风格参考。照片用于模板参考，不代表人物同意其肖像被展示为本项目生成成果。
