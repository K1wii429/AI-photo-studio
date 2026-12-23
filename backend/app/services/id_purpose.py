"""F43 用途规则校验与 F45 批量排版及多规格导出。"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from ..core.config import settings
from . import imaging
from .photo_tools import crop_image, inspect_image
from .studio_images import BACKGROUNDS, ID_SPECS, compose_id, save_output

DISCLAIMER = (
    "本校验结果依据公开常见规格供参考核对，不代表官方考试或出入境机构的正式审核结论，"
    "提交前请以对应受理机构的最新通知为准。"
)

PURPOSE_RULES: dict[str, dict] = {
    "general_one_inch": {
        "code": "general_one_inch",
        "name": "常规一寸照（简历/校园/入职）",
        "source": "常见一寸证件照通用规范（25×35mm @ 300 DPI）",
        "effective_date": "2026-01-01",
        "version": "1.0",
        "spec": "one_inch",
        "target_size": [295, 413],
        "allowed_backgrounds": ["white", "blue", "red"],
        "min_head_ratio": 0.25,
        "max_head_ratio": 0.65,
        "max_kb": 1024,
        "dpi": 300,
        "notes": "支持白/蓝/红底，单人正面清晰无遮挡。",
    },
    "cet_exam": {
        "code": "cet_exam",
        "name": "四六级 / 高校报名参考",
        "source": "全国大学英语四六级报名常见浅色/蓝底照片要求（参考）",
        "effective_date": "2026-01-01",
        "version": "1.0",
        "spec": "one_inch",
        "target_size": [295, 413],
        "allowed_backgrounds": ["blue", "white"],
        "min_head_ratio": 0.30,
        "max_head_ratio": 0.62,
        "max_kb": 200,
        "dpi": 300,
        "notes": "建议使用蓝底或浅底，正面免冠且文件体积适中。",
    },
    "civil_service": {
        "code": "civil_service",
        "name": "公务员 / 事业单位报名参考",
        "source": "常见公考报名审核工具参考规格（295×413px，蓝/白底）",
        "effective_date": "2026-01-01",
        "version": "1.0",
        "spec": "one_inch",
        "target_size": [295, 413],
        "allowed_backgrounds": ["blue", "white"],
        "min_head_ratio": 0.32,
        "max_head_ratio": 0.62,
        "max_kb": 100,
        "dpi": 300,
        "notes": "正面免冠，双眼清晰无反光，头部占比适中。",
    },
    "passport_visa": {
        "code": "passport_visa",
        "name": "护照 / 签证小二寸参考",
        "source": "出入境小二寸 33×48mm（390×567px）白底参考规范",
        "effective_date": "2026-01-01",
        "version": "1.0",
        "spec": "small_two_inch",
        "target_size": [390, 567],
        "allowed_backgrounds": ["white"],
        "min_head_ratio": 0.35,
        "max_head_ratio": 0.65,
        "max_kb": 500,
        "dpi": 300,
        "notes": "必须使用纯白背景，露双耳、不戴反光眼镜、表情自然。",
    },
    "social_avatar": {
        "code": "social_avatar",
        "name": "职业平台 / 社交头像",
        "source": "通用 1:1 头像规范（512×512px）",
        "effective_date": "2026-01-01",
        "version": "1.0",
        "spec": "avatar",
        "target_size": [512, 512],
        "allowed_backgrounds": ["white", "blue", "red", "original"],
        "min_head_ratio": 0.22,
        "max_head_ratio": 0.72,
        "max_kb": 2048,
        "dpi": 300,
        "notes": "面部清晰居中即可，背景风格相对宽松。",
    },
}

PAPER_SIZES: dict[str, tuple[str, tuple[int, int]]] = {
    "five_inch": ("5寸相纸 (1500×1050)", (1500, 1050)),
    "six_inch": ("6寸相纸 (1795×1205)", (1795, 1205)),
    "a4": ("A4 排版纸 (2480×3508)", (2480, 3508)),
}


def list_purpose_rules() -> list[dict]:
    return list(PURPOSE_RULES.values())


def _estimate_background_color(rgb: np.ndarray) -> tuple[str, float]:
    """根据四角与顶部边缘像素估算背景底色及均匀度。"""
    h, w = rgb.shape[:2]
    band = max(6, min(h, w) // 16)
    samples = np.concatenate([
        rgb[:band, :band].reshape(-1, 3),
        rgb[:band, w - band:].reshape(-1, 3),
        rgb[:band, w // 4: 3 * w // 4].reshape(-1, 3),
    ], axis=0).astype(np.float32)
    mean = samples.mean(axis=0)
    std = float(samples.std())
    distances = {
        name: float(np.linalg.norm(mean - np.array(color, dtype=np.float32)))
        for name, color in BACKGROUNDS.items()
    }
    nearest = min(distances, key=distances.get)
    if std > 48.0 or distances[nearest] > 75.0:
        return "other", round(std, 2)
    return nearest, round(std, 2)


def validate_photo_for_purpose(image_path: str, purpose: str) -> dict:
    """F43 根据用途规则逐项校验照片，输出结构化核查报告。"""
    if purpose not in PURPOSE_RULES:
        raise ValueError(f"不支持的用途规则：{purpose}")
    rule = PURPOSE_RULES[purpose]
    path = Path(image_path)
    file_kb = round(path.stat().st_size / 1024.0, 1)

    with Image.open(path) as img:
        normalized = ImageOps.exif_transpose(img).convert("RGB")
        w, h = normalized.size
        rgb = np.asarray(normalized)

    quality = inspect_image(Image.fromarray(rgb, "RGB"))
    checks: list[dict] = []

    # 1. 基础画质与人脸质检
    checks.append({
        "item": "单人正面与五官清晰度",
        "passed": bool(quality["passed"]),
        "expected": "单人正面、睁眼、姿态端正、清晰无明显遮挡",
        "actual": f"检测到 {quality['face_count']} 张人脸" + (
            "，质检通过" if quality["passed"] else "：" + "；".join(quality["issues"])
        ),
        "message": "通过" if quality["passed"] else "请根据提示重拍或更换清晰正面照",
    })

    # 2. 分辨率检查（允许常见社交平台导出产生的 2 像素内压缩取整误差）
    tw, th = rule["target_size"]
    res_ok = w >= tw - 2 and h >= th - 2
    checks.append({
        "item": "分辨率与像素尺寸",
        "passed": res_ok,
        "expected": f"不小于 {tw}×{th} px",
        "actual": f"{w}×{h} px",
        "message": "分辨率充足" if res_ok else "原图分辨率偏低，可能影响放大清晰度",
    })

    # 3. 头部/人脸占比检查
    head_ratio = 0.0
    ratio_ok = False
    if quality["faces"]:
        face = quality["faces"][0]
        head_ratio = round(face["height"] / max(h, 1), 3)
        ratio_ok = rule["min_head_ratio"] <= head_ratio <= rule["max_head_ratio"]
    checks.append({
        "item": "人脸纵向占比",
        "passed": ratio_ok,
        "expected": f"{int(rule['min_head_ratio'] * 100)}%–{int(rule['max_head_ratio'] * 100)}%",
        "actual": f"{round(head_ratio * 100, 1)}%" if head_ratio else "未检测到人脸",
        "message": "人脸比例适中" if ratio_ok else "可使用智能裁剪或调整拍摄距离以优化头部比例",
    })

    # 4. 背景底色估算
    bg_name, bg_std = _estimate_background_color(rgb)
    bg_ok = "original" in rule["allowed_backgrounds"] or bg_name in rule["allowed_backgrounds"]
    checks.append({
        "item": "背景底色与均匀度",
        "passed": bg_ok,
        "expected": "允许底色：" + "/".join(rule["allowed_backgrounds"]),
        "actual": f"估算底色：{bg_name}（边缘波动 {bg_std}）",
        "message": "底色符合要求" if bg_ok else "建议通过证件照制作页或背景替换功能更换为规范纯色底",
    })

    # 5. 文件体积上限
    size_ok = file_kb <= rule["max_kb"]
    checks.append({
        "item": "文件大小参考",
        "passed": size_ok,
        "expected": f"≤ {rule['max_kb']} KB",
        "actual": f"{file_kb} KB",
        "message": "体积符合参考范围" if size_ok else "文件略大，导出标准规格证件照后通常会自动压缩至规范体积",
    })

    return {
        "passed": all(item["passed"] for item in checks),
        "purpose": purpose,
        "rule": rule,
        "checks": checks,
        "disclaimer": DISCLAIMER,
    }


def render_sheet(image: Image.Image, paper: str = "six_inch") -> Image.Image:
    """按指定相纸规格（5寸/6寸/A4）一页多张居中排版。"""
    if paper not in PAPER_SIZES:
        raise ValueError(f"不支持的排版相纸规格：{paper}")
    _, (pw, ph) = PAPER_SIZES[paper]
    canvas = Image.new("RGB", (pw, ph), "white")
    w, h = image.size
    margin, gap = 36, 24
    cols = (pw - margin * 2 + gap) // (w + gap)
    rows = (ph - margin * 2 + gap) // (h + gap)
    if cols < 1 or rows < 1:
        raise ValueError("照片尺寸超出所选排版纸张范围")
    left = (pw - (cols * w + (cols - 1) * gap)) // 2
    top = (ph - (rows * h + (rows - 1) * gap)) // 2
    for row in range(rows):
        for col in range(cols):
            canvas.paste(image, (left + col * (w + gap), top + row * (h + gap)))
    return canvas


def batch_export_idphotos(
    image_path: str,
    *,
    specs: list[str],
    backgrounds: list[str],
    sheets: list[str] | None = None,
    hair_refine: bool = False,
) -> tuple[bytes, dict]:
    """F45 单张原图一键多规格与多纸张排版批量导出 ZIP。"""
    valid_specs = [s for s in specs if s in ID_SPECS]
    valid_bgs = [b for b in backgrounds if b in BACKGROUNDS]
    valid_sheets = [p for p in (sheets or []) if p in PAPER_SIZES]
    if not valid_specs or not valid_bgs:
        raise ValueError("请至少选择一个有效证件照规格和一种底色")

    with Image.open(image_path) as img:
        quality = inspect_image(img)
    if not quality["passed"] or not quality["faces"]:
        raise ValueError("原始照片未通过质检，无法批量导出：" + "；".join(quality["issues"]))

    # 对每个规格只抠图一次并复用前景生成多种底色与多种排版
    buf = io.BytesIO()
    manifest_items: list[dict] = []
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for spec in valid_specs:
            cropped, _ = crop_image(image_path, spec, quality["faces"][0])
            cropped_path = save_output(cropped, f"batch_crop_{spec}")
            fg_path = None
            try:
                web_path, mock = imaging.run_matting(cropped_path, hair_refine=hair_refine)
                if mock:
                    raise ValueError("真实抠图服务未就绪，无法执行批量证件照导出")
                name = web_path.removeprefix("/files/outputs/")
                fg_path = settings.OUTPUT_DIR / name
                with Image.open(fg_path) as fg:
                    for bg in valid_bgs:
                        single = compose_id(fg, spec, bg)
                        single_buf = io.BytesIO()
                        single.save(single_buf, "JPEG", quality=95, dpi=(300, 300))
                        single_name = f"singles/{spec}_{bg}.jpg"
                        zf.writestr(single_name, single_buf.getvalue())
                        manifest_items.append({
                            "file": single_name,
                            "type": "single",
                            "spec": spec,
                            "background": bg,
                            "size": list(single.size),
                            "dpi": 300,
                        })
                        for paper in valid_sheets:
                            sheet = render_sheet(single, paper)
                            sheet_buf = io.BytesIO()
                            sheet.save(sheet_buf, "JPEG", quality=95, dpi=(300, 300))
                            sheet_name = f"sheets/{spec}_{bg}_{paper}.jpg"
                            zf.writestr(sheet_name, sheet_buf.getvalue())
                            manifest_items.append({
                                "file": sheet_name,
                                "type": "sheet",
                                "spec": spec,
                                "background": bg,
                                "paper": paper,
                                "size": list(sheet.size),
                                "dpi": 300,
                            })
            finally:
                Path(cropped_path).unlink(missing_ok=True)
                if fg_path is not None:
                    fg_path.unlink(missing_ok=True)

        manifest = {
            "count": len(manifest_items),
            "specs": valid_specs,
            "backgrounds": valid_bgs,
            "sheets": valid_sheets,
            "disclaimer": DISCLAIMER,
            "items": manifest_items,
        }
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return buf.getvalue(), manifest
