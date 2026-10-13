# 首页横幅与动效设计（2026-10-12）

按用户最新反馈，替换竖版照片塞入横板的处理，取消首张抖动运镜视频。三张横幅实际尺寸均为 1672×941；保留原竖图供风格卡片与其他模块使用。

| 场景 | 构图 | 动效 |
|---|---|---|
| 暗色棚拍 | 原横幅，人物右侧 | 人物静止，左侧背景补光透明度 .015–.065，14 秒周期 |
| 自然写真 | 新横幅，花园与山海环境，人物右侧 | 左侧环境暖光透明度 .025–.09，18 秒周期 |
| 毕业纪念 | 新横幅，校园树木与建筑，完整学士帽 | 静态照片，只有切换时淡入淡出 |

统一 1.2 秒交叉淡化，6 秒轮播；右下角可暂停轮播和环境光。减少动态偏好禁用自动切换、光效和淡化。图片不位移、不缩放、不变形，不用整图移动模拟发丝。移动端图片在上半区、正文下半区，适配横图构图。

使用内置 image_gen 编辑既有写真及毕业照，提示词如下。生成结果复制到 frontend/public/images/portrait-landscape-v2.png 与 graduation-landscape-v2.png，Vue 和 React 参考版共享素材。

## 写真提示词
Use case: identity-preserve. Edit the supplied portrait into a real panoramic landscape photograph, 2048x1152, for a dark photography studio homepage banner. Preserve this exact woman's face, hair, white knitted sweater, relaxed over-shoulder pose, realistic skin and golden-hour photography. Recompose the woman on the right third, head fully visible with generous space above, upper torso visible. Expand the real scene horizontally into a sunlit Mediterranean garden terrace overlooking hills, stone architecture, subtle out of focus olive leaves. Left 50 percent is quiet, darker shaded foliage and terrace, suitable for white website text, but is still a real photographed environment; no black panels. Warm natural restrained cinematic photography. No text, UI, frame, watermark, collage, duplicated people. Output landscape image only.

## 毕业照提示词
Use case: identity-preserve. Edit the supplied graduation portrait into a panoramic 2048x1152 landscape homepage photograph. Preserve this exact woman's facial features, smiling expression, long hair, black graduation cap with tassel and black academic gown, white collar, realistic skin, golden-hour mood. Recompose the woman on the right third, waist-up, entire graduation cap inside frame with generous headroom. Extend a real elegant campus scene across the whole wide image: distant soft-focus stone university buildings, trees, shaded garden walkway. Left 50 percent is naturally darker quiet shaded campus and foliage with few distracting details, suitable for white overlay headline. Natural editorial photography, warm muted green and gold. No text, no UI, no watermark, no collage, no black panels, no additional people. Landscape image only.


## 验证

Vue 7 项单元测试通过，Vue 与 React 参考版生产构建通过。浏览器确认三张素材宽高 1672×941，手动切换正常，首屏 video 元素数量为 0，所有照片 transform 和 animation 均为 none。暂停开关已验证。页面截图见 vue-portrait.png、vue-graduation.png。
