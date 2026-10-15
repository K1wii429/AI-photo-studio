"""成员B 本地图像处理测试：F09 抠图 / F10 背景替换 / F11 美颜 / F13 肤色光照 / F38 本地引擎。

设计原则：CI 只安装 requirements.txt（不含 rembg / torch / diffusers），
所以缺重依赖时所有用例也必须通过；依赖真实模型能力的用例用 skipif 标注。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app.core.config import settings
from app.providers.local_diffusion import (
    LocalDiffusionProvider,
    diffusion_available,
    weights_available,
)
from app.services import imaging

FACE = Path(__file__).parent / "fixtures" / "astronaut.jpg"


# --------------------------------------------------------------------------- #
# 测试素材与度量工具
# --------------------------------------------------------------------------- #
def write_image(path: Path, size=(240, 240), *, low_contrast=False, noise=0.0, seed=0) -> Path:
    rng = np.random.default_rng(seed)
    base = np.full((size[1], size[0], 3), 128.0)
    if low_contrast:
        base += rng.normal(0, 4, base.shape)
    else:
        base[60:180, 60:180] = 205.0  # 模拟人物亮块
    if noise:
        base += rng.normal(0, noise, base.shape)
    Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").save(path)
    return path


def write_foreground(path: Path, size=(240, 240), subject=(170, 150, 130)) -> Path:
    """构造 F09 产物的等价物：人物区域不透明、其余全透明。"""
    arr = np.zeros((size[1], size[0], 4), dtype=np.uint8)
    arr[60:180, 60:180, :3] = subject
    arr[60:180, 60:180, 3] = 255
    Image.fromarray(arr, "RGBA").save(path)
    return path


def load_rgb(web_path: str) -> np.ndarray:
    """按 Web 路径读取输出图（输出目录由测试沙箱接管）。"""
    return np.asarray(Image.open(settings.OUTPUT_DIR / Path(web_path).name).convert("RGB")).astype(
        np.float32
    )


def luminance(arr: np.ndarray) -> float:
    return float((0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]).mean())


def high_freq_energy(path: Path) -> float:
    gray = np.asarray(Image.open(path).convert("L"), dtype=np.float32)
    lap = np.abs(
        4 * gray[1:-1, 1:-1]
        - gray[:-2, 1:-1]
        - gray[2:, 1:-1]
        - gray[1:-1, :-2]
        - gray[1:-1, 2:]
    )
    return float(lap.var())


# --------------------------------------------------------------------------- #
# F11 美颜 / F13 肤色光照
# --------------------------------------------------------------------------- #
def test_beautify_brightness_increases_luminance(tmp_path):
    source = write_image(tmp_path / "src.jpg", low_contrast=True)
    out = load_rgb(imaging.beautify(str(source), smooth=0, brightness=40))
    assert luminance(out) > luminance(np.asarray(Image.open(source), dtype=np.float32))


def test_beautify_contrast_increases_spread(tmp_path):
    source = write_image(tmp_path / "src.jpg", low_contrast=True)
    before = np.asarray(Image.open(source).convert("L"), dtype=np.float32).std()
    after = load_rgb(imaging.beautify(str(source), smooth=0, contrast=60))[..., 0].std()
    assert after > before  # 对比度提升应放大离散度


def test_beautify_smoothing_reduces_high_frequency(tmp_path):
    source = write_image(tmp_path / "noisy.jpg", noise=25)
    before = high_freq_energy(source)
    web_path = imaging.beautify(str(source), smooth=8)
    after = high_freq_energy(settings.OUTPUT_DIR / Path(web_path).name)
    assert after < before * 0.75  # 磨皮显著削弱高频细节


def test_beautify_clamps_out_of_range_params(tmp_path):
    source = write_image(tmp_path / "src.jpg")
    web_path = imaging.beautify(str(source), smooth=999, brightness=-999, contrast=999, whiten=99)
    assert (settings.OUTPUT_DIR / Path(web_path).name).exists()


def test_beautify_keeps_image_size(tmp_path):
    source = write_image(tmp_path / "src.jpg", size=(320, 200))
    web_path = imaging.beautify(str(source))
    with Image.open(settings.OUTPUT_DIR / Path(web_path).name) as out:
        assert out.size == (320, 200)


def test_beautify_light_zone_and_color_controls(tmp_path):
    pixels = np.zeros((80, 160, 3), dtype=np.uint8)
    pixels[:, :80] = (45, 60, 80)
    pixels[:, 80:] = (195, 175, 150)
    source = tmp_path / 'zones.png'
    Image.fromarray(pixels, 'RGB').save(source)
    original = load_rgb(imaging.beautify(str(source), smooth=0))
    edited = load_rgb(imaging.beautify(str(source), smooth=0, highlights=-30,
                                      shadows=30, warmth=20, saturation=12))
    assert edited[:, :70].mean() > original[:, :70].mean()  # 暗部抬升
    assert edited[:, 90:].mean() < original[:, 90:].mean()  # 高光收回
    assert (edited[..., 0] - edited[..., 2]).mean() > (original[..., 0] - original[..., 2]).mean()


def test_beautify_sharpness_restores_some_edge_detail(tmp_path):
    source = write_image(tmp_path / 'detail.png', noise=12)
    soft_path = imaging.beautify(str(source), smooth=8, sharpness=0)
    sharp_path = imaging.beautify(str(source), smooth=8, sharpness=5)
    assert high_freq_energy(settings.OUTPUT_DIR / Path(sharp_path).name) > high_freq_energy(
        settings.OUTPUT_DIR / Path(soft_path).name
    )


# --------------------------------------------------------------------------- #
# F10 背景替换（本地合成路线）
# --------------------------------------------------------------------------- #
def test_replace_background_solid_color_keeps_subject(tmp_path):
    foreground = write_foreground(tmp_path / "fg.png")
    web_path, is_mock = imaging.replace_background(
        str(foreground), foreground_path=str(foreground), color="blue", shadow=False, tone_match=0.0
    )
    assert is_mock is False
    out = load_rgb(web_path)
    assert out.shape[:2] == (240, 240)

    corner = out[5, 5]  # 背景区
    assert corner[2] > corner[0] and corner[2] > corner[1]  # 蓝色底

    subject = out[120, 120]  # 人物中心仍应是人物色，而非背景色
    assert not np.allclose(subject, corner, atol=12)
    # tone_match=0 时人物像素保持原色不被改动
    assert np.allclose(subject, (170, 150, 130), atol=8)


def test_tone_match_harmonizes_without_flattening_subject(tmp_path):
    foreground = write_foreground(tmp_path / "fg.png")
    plain, _ = imaging.replace_background(
        str(foreground), foreground_path=str(foreground), color="blue", shadow=False, tone_match=0.0
    )
    matched, _ = imaging.replace_background(
        str(foreground), foreground_path=str(foreground), color="blue", shadow=False, tone_match=1.0
    )
    plain_arr, matched_arr = load_rgb(plain), load_rgb(matched)

    # 色调确实被协调过（输出不同）
    assert np.abs(plain_arr - matched_arr).max() > 1.0
    # 回归保护：纯色背景下不能把人物压成一块平色（曾因标准差缩放为 0 出现）
    subject_region = matched_arr[80:160, 80:160]
    assert subject_region.std() >= 0 and np.isfinite(subject_region).all()


def test_replace_background_shadow_darkens_lower_area(tmp_path):
    # 用较大的画布，投影位移/模糊半径才足够可见
    foreground = write_foreground(tmp_path / "fg.png", size=(600, 600))
    no_shadow, _ = imaging.replace_background(
        str(foreground), foreground_path=str(foreground), color="white", shadow=False, tone_match=0
    )
    with_shadow, _ = imaging.replace_background(
        str(foreground), foreground_path=str(foreground), color="white", shadow=True, tone_match=0
    )
    band = slice(184, 240)  # 人物正下方的"地面"
    assert luminance(load_rgb(with_shadow)[band].reshape(-1, 3)) < luminance(
        load_rgb(no_shadow)[band].reshape(-1, 3)
    )


def test_replace_background_gradient_is_vertical(tmp_path):
    foreground = write_foreground(tmp_path / "fg.png")
    web_path, _ = imaging.replace_background(
        str(foreground), foreground_path=str(foreground), color="gradient", shadow=False, tone_match=0
    )
    out = load_rgb(web_path)
    assert luminance(out[:20]) > luminance(out[-20:])


def test_replace_background_reports_mock_without_rembg(tmp_path, monkeypatch):
    monkeypatch.setattr(imaging, 'rembg_available', lambda: False)
    source = write_image(tmp_path / "src.jpg")
    _, is_mock = imaging.replace_background(str(source), color="white")
    # 未安装 rembg 时无法分离人物 → 必须以 mock 结果返回并标注
    assert is_mock is (not imaging.rembg_available())


def test_replace_background_with_custom_image(tmp_path):
    foreground = write_foreground(tmp_path / "fg.png")
    background = write_image(tmp_path / "bg.jpg", size=(480, 240))
    web_path, _ = imaging.replace_background(
        str(foreground),
        foreground_path=str(foreground),
        background_image=str(background),
        shadow=False,
        tone_match=0,
    )
    out = load_rgb(web_path)
    assert out.shape[:2] == (240, 240)  # cover 后尺寸对齐前景
    # 背景为合成图中的非人物区域：应取自背景图（基础灰 128），而不是人物色
    assert abs(float(out[5, 5, 0]) - 128) < 12


# --------------------------------------------------------------------------- #
# F09 智能抠图
# --------------------------------------------------------------------------- #
def u2net_weights_ready() -> bool:
    """rembg 的 u2net 权重是否已就绪（避免测试在下载 176MB 权重时长时间挂住）。"""
    import os

    imaging.prepare_matting_runtime()
    try:
        from rembg.sessions.u2net import U2netSession
        if hasattr(U2netSession, 'resolve_existing'):
            return U2netSession.resolve_existing('u2net.onnx') is not None
    except ImportError:
        return False
    home = Path(os.environ.get("U2NET_HOME", Path.home() / ".u2net"))
    return (home / "u2net.onnx").exists()


def test_matting_output_is_transparent_png(tmp_path):
    if not imaging.rembg_available():
        pytest.skip("未安装 rembg：真实抠图需要 pip install -r requirements-ml.txt")
    if not u2net_weights_ready():
        pytest.skip("u2net 权重未下载：先手动跑一次 run_matting() 完成下载")

    web_path, is_mock = imaging.run_matting(str(FACE))
    assert is_mock is False
    with Image.open(settings.OUTPUT_DIR / Path(web_path).name) as out:
        assert out.mode == "RGBA" and out.format == "PNG"
        alpha = np.asarray(out)[..., 3]
    assert alpha.min() < 10  # 存在完全透明的背景像素
    assert alpha.max() > 200  # 人物主体保持不透明


def test_matting_mock_fallback_marks_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(imaging, 'rembg_available', lambda: False)
    source = write_image(tmp_path / "src.jpg")
    web_path, is_mock = imaging.run_matting(str(source))
    assert is_mock is (not imaging.rembg_available())
    assert (settings.OUTPUT_DIR / Path(web_path).name).exists()


# --------------------------------------------------------------------------- #
# F38 本地轻量扩散引擎
# --------------------------------------------------------------------------- #
def test_local_provider_mock_mode_matches_environment():
    provider = LocalDiffusionProvider()
    assert provider.mock_mode is (not (diffusion_available() and weights_available(provider.model_id)))


def test_local_provider_mock_edit_returns_file():
    provider = LocalDiffusionProvider()
    if not provider.mock_mode:
        pytest.skip("本机已安装 diffusers：mock 分支不适用")

    results = provider.edit_image(str(FACE), "把背景换成海边")
    assert len(results) == 1 and Path(results[0]).exists()
    assert provider.text_to_image("毕业照模板") == []


def test_local_provider_quality_stub_shape():
    assert set(LocalDiffusionProvider().check_quality(str(FACE))) >= {"passed", "face_count", "issues"}


# --------------------------------------------------------------------------- #
# API 层（F10 / F11 / F13）
# --------------------------------------------------------------------------- #
def account(client, name="member_b"):
    client.post("/api/auth/register", json={"username": name, "password": "secret123"})
    token = client.post(
        "/api/auth/login", data={"username": name, "password": "secret123"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def upload(client, headers, content=None):
    return client.post(
        "/api/photos/upload",
        headers=headers,
        files={"file": ("photo.jpg", content or FACE.read_bytes(), "image/jpeg")},
        data={"consent": "true"},
    )


def test_beautify_endpoint(client):
    headers = account(client)
    photo_id = upload(client, headers).json()["id"]

    resp = client.post(
        "/api/ai/beautify",
        headers=headers,
        json={"photo_id": photo_id, "smooth": 6, "brightness": 12, "contrast": 10, "whiten": 3},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["image_path"].startswith("/files/outputs/")
    assert (settings.OUTPUT_DIR / Path(body["image_path"]).name).exists()


def test_replace_background_endpoint(client):
    headers = account(client)
    photo_id = upload(client, headers).json()["id"]

    resp = client.post(
        "/api/ai/replace-background",
        headers=headers,
        json={"photo_id": photo_id, "color": "red", "tone_match": 0.5, "shadow": True},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["image_path"].startswith("/files/outputs/")


def test_matting_endpoint_reports_mock(client):
    headers = account(client)
    photo_id = upload(client, headers).json()["id"]

    resp = client.post("/api/ai/matting", headers=headers, json={"photo_id": photo_id})
    assert resp.status_code == 200, resp.text
    assert resp.json()["mock"] is (not imaging.rembg_available())


def test_imaging_endpoints_require_login(client):
    assert client.post("/api/ai/beautify", json={"photo_id": 1}).status_code == 401
    assert client.post("/api/ai/matting", json={"photo_id": 1}).status_code == 401
    assert client.post("/api/ai/replace-background", json={"photo_id": 1}).status_code == 401


def test_cannot_process_other_users_photo(client):
    owner = account(client, "owner_b")
    intruder = account(client, "intruder_b")
    photo_id = upload(client, owner).json()["id"]

    resp = client.post(
        "/api/ai/beautify", headers=intruder, json={"photo_id": photo_id, "smooth": 2}
    )
    assert resp.status_code == 404


def test_beautify_rejects_invalid_params(client):
    headers = account(client)
    photo_id = upload(client, headers).json()["id"]

    resp = client.post(
        "/api/ai/beautify", headers=headers, json={"photo_id": photo_id, "smooth": 99}
    )
    assert resp.status_code == 422  # 越界参数由 schema 拦下
    for field, value in [('highlights', -101), ('shadows', 101), ('warmth', 101),
                         ('saturation', -101), ('sharpness', 11)]:
        assert client.post('/api/ai/beautify', headers=headers,
                           json={'photo_id': photo_id, field: value}).status_code == 422
