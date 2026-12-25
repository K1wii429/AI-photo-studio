"""Dependency/weight gates and SD-Turbo invocation contract, without network calls."""

from types import SimpleNamespace

import pytest
from PIL import Image

from app.core.config import settings
from app.providers import local_diffusion


def test_libraries_without_cached_weights_stay_mock(monkeypatch, tmp_path):
    monkeypatch.setattr(local_diffusion, 'diffusion_available', lambda: True)
    monkeypatch.setattr(settings, 'LOCAL_DIFFUSION_MODEL', str(tmp_path / 'missing'))
    assert local_diffusion.LocalDiffusionProvider().mock_mode


def test_default_model_id_resolves_to_prepared_backend_models_dir(monkeypatch, tmp_path):
    bundled = tmp_path / 'models' / 'sd-turbo'
    bundled.mkdir(parents=True)
    (bundled / 'model_index.json').write_text('{}', encoding='utf-8')
    monkeypatch.setattr(local_diffusion, 'BASE_DIR', tmp_path)
    assert local_diffusion._resolve_model_source('stabilityai/sd-turbo') == str(bundled)
    assert local_diffusion._resolve_model_source('custom/path') == 'custom/path'


def test_img2img_strength_zero_keeps_source_without_inference(monkeypatch, tmp_path):
    monkeypatch.setattr(local_diffusion.LocalDiffusionProvider, 'mock_mode', property(lambda _: False))
    source = tmp_path / 'source.png'
    Image.new('RGB', (32, 32), 'red').save(source)
    provider = local_diffusion.LocalDiffusionProvider()
    monkeypatch.setattr(provider, '_pipeline', lambda _: (_ for _ in ()).throw(
        AssertionError('strength zero must not run a pipeline')))
    results = provider.edit_image(str(source), 'preserve', {'strength': 0, 'n': 2})
    assert len(results) == 2
    assert all(Image.open(path).tobytes() == Image.open(source).tobytes() for path in results)


def test_img2img_uses_enough_steps_for_low_strength(monkeypatch, tmp_path):
    monkeypatch.setattr(local_diffusion.LocalDiffusionProvider, 'mock_mode', property(lambda _: False))
    source = tmp_path / 'source.png'
    Image.new('RGB', (32, 32), 'red').save(source)
    provider = local_diffusion.LocalDiffusionProvider()
    calls = []
    def pipeline(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(images=[kwargs['image']])
    monkeypatch.setattr(provider, '_pipeline', lambda _: pipeline)
    provider.edit_image(str(source), 'preserve', {'strength': 0.2, 'steps': 2})
    assert calls[0]['strength'] == 0.2
    assert int(calls[0]['strength'] * calls[0]['num_inference_steps']) >= 1


def test_pipeline_cache_separates_devices_and_only_loads_cached_weights(monkeypatch):
    import sys
    calls = []
    class Factory:
        @staticmethod
        def from_pretrained(model_id, **kwargs):
            calls.append(kwargs)
            assert kwargs.get('local_files_only') is True
            return SimpleNamespace(to=lambda device: SimpleNamespace(
                device=device, set_progress_bar_config=lambda **_: None))
    monkeypatch.setitem(sys.modules, 'torch', SimpleNamespace(float16='f16', float32='f32'))
    monkeypatch.setitem(sys.modules, 'diffusers', SimpleNamespace(
        AutoPipelineForImage2Image=Factory, AutoPipelineForText2Image=Factory))
    local_diffusion._PIPELINES.clear()
    cpu = local_diffusion.LocalDiffusionProvider()
    gpu = local_diffusion.LocalDiffusionProvider()
    gpu.device = 'cuda'
    assert cpu._pipeline('img2img').device == 'cpu'
    assert gpu._pipeline('img2img').device == 'cuda'
    assert len(calls) == 2
    local_diffusion._PIPELINES.clear()


@pytest.mark.parametrize('size,expected', [
    ((1024, 1536), (344, 512)), ((1536, 1024), (512, 344)),
    ((1024, 1024), (512, 512)), ((320, 200), (320, 200)),
])
def test_img2img_bounds_cpu_resolution_and_keeps_aspect(monkeypatch, tmp_path, size, expected):
    monkeypatch.setattr(local_diffusion.LocalDiffusionProvider, 'mock_mode', property(lambda _: False))
    source = tmp_path / 'source.png'
    Image.new('RGB', size, 'red').save(source)
    provider = local_diffusion.LocalDiffusionProvider()
    calls = []
    def pipeline(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(images=[kwargs['image']])
    monkeypatch.setattr(provider, '_pipeline', lambda _: pipeline)
    provider.edit_image(str(source), 'portrait', {'strength': .5, 'steps': 2})
    assert calls[0]['image'].size == expected
    assert max(calls[0]['image'].size) <= 512
    assert abs((expected[0] / expected[1]) / (size[0] / size[1]) - 1) < .02
    with Image.open(source) as original:
        assert original.size == size


def test_text_and_image_pipelines_share_weight_components(monkeypatch):
    import sys
    torch = pytest.importorskip('torch', reason='Weight storage verification requires optional PyTorch')
    loads = []
    class Pipeline:
        def __init__(self, unet=None):
            self.unet = unet if unet is not None else torch.nn.Linear(2, 2)
        def to(self, device):
            return self
        def set_progress_bar_config(self, **kwargs):
            pass
    class Factory:
        @staticmethod
        def from_pretrained(*args, **kwargs):
            loads.append('disk')
            return Pipeline()
        @staticmethod
        def from_pipe(pipe):
            return Pipeline(pipe.unet)
    monkeypatch.setitem(sys.modules, 'diffusers', SimpleNamespace(
        AutoPipelineForImage2Image=Factory, AutoPipelineForText2Image=Factory))
    local_diffusion._PIPELINES.clear()
    provider = local_diffusion.LocalDiffusionProvider()
    text = provider._pipeline('txt2img')
    image = provider._pipeline('img2img')
    assert text.unet is image.unet
    assert text.unet.weight.data_ptr() == image.unet.weight.data_ptr()
    assert loads == ['disk']
    local_diffusion._PIPELINES.clear()


def test_shared_pipeline_inference_is_serialized(monkeypatch, tmp_path):
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor
    monkeypatch.setattr(local_diffusion.LocalDiffusionProvider, 'mock_mode', property(lambda _: False))
    source = tmp_path / 'source.png'
    Image.new('RGB', (64, 64), 'red').save(source)
    provider = local_diffusion.LocalDiffusionProvider()
    gate = threading.Barrier(2)
    state_lock = threading.Lock()
    state = {'active': 0, 'maximum': 0}
    def pipeline(**kwargs):
        with state_lock:
            state['active'] += 1
            state['maximum'] = max(state['maximum'], state['active'])
        time.sleep(.1)
        with state_lock:
            state['active'] -= 1
        return SimpleNamespace(images=[Image.new('RGB', (64, 64), 'blue')])
    monkeypatch.setattr(provider, '_pipeline', lambda _: pipeline)
    def invoke(kind):
        gate.wait(timeout=2)
        return (provider.text_to_image('portrait') if kind == 'text'
                else provider.edit_image(str(source), 'portrait'))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(invoke, ['text', 'image']))
    assert all(len(paths) == 1 for paths in results)
    assert state['maximum'] == 1
