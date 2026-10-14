"""F38 本地轻量扩散引擎验收脚本（成员B）。

用法：
    python scripts/verify_local_diffusion.py            # 文生图 + 图生图 各跑一次
    python scripts/verify_local_diffusion.py --text     # 仅文生图
    python scripts/verify_local_diffusion.py --edit     # 仅图生图（用测试fixture）

验收标准（技术方案第 38 条）：
    diffusers + SD-Turbo 在 CPU 上完成文生图与图生图，输出真实图片文件。

说明：
    - 首次运行会自动下载 SD-Turbo 权重（约 3.4GB）到 HuggingFace 缓存，耗时取决于带宽
    - 未安装重依赖（requirements-ml.txt）时脚本友好退出，不影响 CI
    - CPU 上 256px / 2 步约 5-20 秒；512px 约翻倍
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser(description="F38 本地扩散引擎验收")
    parser.add_argument("--text", action="store_true", help="仅文生图")
    parser.add_argument("--edit", action="store_true", help="仅图生图")
    parser.add_argument("--size", type=int, default=256, help="输出边长（默认 256，CPU 友好）")
    args = parser.parse_args()

    from app.providers.local_diffusion import LocalDiffusionProvider, diffusion_available

    if not diffusion_available():
        print("未安装重依赖：请先 pip install -r requirements-ml.txt（CI 不需要）")
        return 1

    provider = LocalDiffusionProvider()
    print(f"模型: {provider.model_id}  设备: {provider.device}  mock_mode: {provider.mock_mode}")
    if provider.mock_mode:
        print("引擎进入 mock 模式，验收不通过")
        return 1

    fixture = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "astronaut.jpg"
    failures = []

    if not args.edit:
        print(f"\n[1/2] 文生图（{args.size}px / 2 步）...")
        results = provider.text_to_image(
            "毕业季学士服学士帽肖像，校园背景，自然光，真实照片质感",
            params={"size": args.size, "steps": 2, "n": 1},
        )
        for path in results:
            ok = Path(path).exists() and Path(path).stat().st_size > 10_000
            print(f"  {'✅' if ok else '❌'} {path}")
            if not ok:
                failures.append(path)
        if not results:
            failures.append("text_to_image 未返回结果")

    if not args.text:
        print(f"\n[2/2] 图生图（{args.size}px / 2 步 / strength 0.55）...")
        results = provider.edit_image(
            str(fixture), "把背景换成樱花树下，保持人物不变", params={"steps": 2, "n": 1}
        )
        for path in results:
            ok = Path(path).exists() and Path(path).stat().st_size > 10_000
            print(f"  {'✅' if ok else '❌'} {path}")
            if not ok:
                failures.append(path)
        if not results:
            failures.append("edit_image 未返回结果")

    print("\n" + ("✅ F38 验收通过" if not failures else f"❌ 验收失败: {failures}"))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
