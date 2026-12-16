# AI 照相馆 · 从选片到修片的交互先例

2026 年 12 月 16 日查证，按仓库 `7d229cc` 的 Vue 入口和接口评估。以下是设计建议，实际交付与测试范围以本次改动和验收记录为准。

## 最值得先做的三件事

### 1. 看中哪张样片，就从它的分类开始

[Google Photos 2026 年 9 月更新](https://blog.google/products-and-platforms/products/photos/google-photos-updates/)把适配照片的怀旧色调 Moods 和改变场景的 Remix 模板分别介绍。[Moods 操作说明](https://support.google.com/photos/thread/469375397)中，Android 用户选图后可以逐个预览模板，保存是另一个明确的动作。

仓库首页已有三张横幅。原版主按钮固定指向 `/studio`，而下方分类卡、风格库和创作室已分别支持 `category` 和 `template`。建议让横幅成为可选样片，点选后显示相应的创作入口。进入工作台时保留所选分类，只有真实模板才携带模板 ID。这样用户能看清下一步要制作什么，也无需为浏览样片启动生成任务。

检查时先选毕业纪念，进入工作台后应仍为毕业纪念。键盘聚焦创作入口时轮播暂停，避免按下按钮前目标改变。样片保持示例身份，项目没有实现 Google 的自适应滤镜时，不能把套用示例当作用户照片的生成预览。

### 2. 取景框告诉人下一步该怎么站

[Pixel 10 Pro Camera Coach，2025 年 9 月 3 日](https://blog.google/products-and-platforms/devices/pixel/how-to-use-camera-coach/)先获取预览，让用户选择拍摄重点，再逐条给出构图、光线和变焦等建议。该产品依赖云端 Gemini。这里借用它逐步提示的方法。

当前 [CameraDialog](../frontend/src/components/creation/CameraDialog.vue) 已调用 [照片引导接口](../backend/app/api/photos.py)，[检测代码](../backend/app/services/photo_tools.py) 已区分人脸太小、太靠边、光线不足等情形。可优先在镜头旁展示一条真实建议，并保留其余问题列表。只有本次返回 `passed` 为真，才把取景虚线收成实线并提示保持姿势。三秒倒计时始终由用户触发。

测试时依次模拟未检测到人脸、多人、光线不足、通过、服务中断。提示与边框应同步，断网后撤掉通过状态。取景反馈只代表当前采样帧，正式照片仍需独立质检。无需增加云端识别请求。

### 3. 修片时按住看原图，松开回到刚才的位置

[Lightroom 移动端手势文档，2026 年 6 月 5 日](https://helpx.adobe.com/lightroom/mobile/get-started/gesture-controls-in-lightroom-for-mobile.html)采用按住照片查看编辑前后的交互。[网页版对比说明，2026 年 11 月 10 日](https://helpx.adobe.com/lightroom/web/get-set-up/learn-the-basics/compare-photos.html)支持联动两幅照片的缩放与平移，可以在相同位置核对细节。

[EditorPage](../frontend/src/pages/creation/EditorPage.vue) 已请求同裁剪的 `beforePreview` 和编辑预览。保留原有分界滑杆，再为窄屏加一个「按住看原图」入口。两张图共用缩放容器，按下临时切换显示，松开恢复分界位置，不动参数、撤销记录或保存状态。仅在两张图都就绪时启用。

验收可放大到 150% 检查眼周，反复按住和松开。指针取消、窗口失焦、松开空格键后都应回到编辑图，网络面板不应因对比动作多发请求。

## 玻璃和按钮怎样配合照片

Apple Developer 于 2025 年 6 月 9 日发布 [WWDC25《Meet Liquid Glass》](https://www.youtube.com/watch?v=IrGYUq1mklk)。以下时间点来自 [Apple Developer 原站逐字稿](https://developer.apple.com/videos/play/wwdc2025/219/)，讲者为 Chan、Shubham 和 Bruno。YouTube 用于确认发布信息和章节，未逐帧观看，不将转录推断为实测动画参数。

| 逐字稿定位 | 演讲要点 | 本项目取舍 |
| --- | --- | --- |
| [03:38](https://developer.apple.com/videos/play/wwdc2025/219/?time=218) · [04:43](https://developer.apple.com/videos/play/wwdc2025/219/?time=283) | 受力形变与光感配合，切换视图时保持控制层连贯 | 按下按钮时收紧边缘光，放开回弹。切页时维持导航位置，移动选中态 |
| [13:04](https://developer.apple.com/videos/play/wwdc2025/219/?time=784) · [13:24](https://developer.apple.com/videos/play/wwdc2025/219/?time=804) | 玻璃优先给浮动导航，避免层层叠加 | 让玻璃承接导航和浮动控制。肤色、衣料和发丝等用来判断效果的区域保持清晰 |
| [14:40](https://developer.apple.com/videos/play/wwdc2025/219/?time=880) · [17:21](https://developer.apple.com/videos/play/wwdc2025/219/?time=1041) | 小范围压暗保证可读，强调色给关键操作 | 分别在亮色毕业照与暗色棚拍上检查按钮文字和焦点环，只调整控件下方的衬底 |
| [18:22](https://developer.apple.com/videos/play/wwdc2025/219/?time=1102) | 减少透明度、增强对比度和减少运动分别解决不同问题 | 为弱化动效保留不移动的选中标记，关闭模糊后仍能读清导航 |

## 查证范围

- 使用 Web 搜索并打开上文原始来源。检索词包括 `Google Photos 2026 photo editing tools styles`、`Pixel 10 camera coach composition`、`Lightroom compare before after long press`、`WWDC25 Meet Liquid Glass` 和 `WWDC25 液态玻璃 设计`。在 YouTube、哔哩哔哩和抖音检索节目，选用原发布方材料。
- Firecrawl 读取 Apple 官方带时间戳的完整转录，并补齐 Web 读取 Google Photos 社区公告时缺少的正文。未下载视频。产品文档支持功能和交互顺序，无法据此判断对留存率、出片质量或操作耗时的影响。
- 仓库基线以本地检出的 [产品要求](../PRODUCT.md)、[实施方案](../docs/AI照相馆-项目实施方案与分工.md)、[首页](../frontend/src/pages/HomePage.vue)、[风格库](../frontend/src/pages/user/StylesPage.vue) 和 [创作室](../frontend/src/pages/creation/StudioPage.vue) 为准。GitHub 连接器与匿名 API 最初返回 404，改用检出的本地文件核验。
