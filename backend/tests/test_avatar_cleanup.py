from types import SimpleNamespace

import pytest
from PIL import Image

from app.core.config import settings
from app.services import studio_generation


def test_avatar_second_save_failure_removes_partial_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, 'OUTPUT_DIR', tmp_path)
    source = tmp_path / 'source.png'
    Image.new('RGB', (800, 1000), 'white').save(source)
    original = source.read_bytes()
    results = [tmp_path / 'result1.png', tmp_path / 'result2.png']
    for path in results:
        Image.new('RGB', (700, 1000), 'blue').save(path)
    provider = SimpleNamespace(name='cloud', mock_mode=False,
                               edit_image=lambda *_: [str(path) for path in results])
    save = studio_generation.save_output
    calls = 0

    def fail_second(image, prefix):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError('Injected save failure')
        return save(image, prefix)

    monkeypatch.setattr(studio_generation, 'save_output', fail_second)
    with pytest.raises(OSError, match='Injected save failure'):
        studio_generation.generate(source, '', {'category': 'avatar', 'n': 2}, provider)
    assert source.read_bytes() == original
    assert list(tmp_path.iterdir()) == [source]


def test_avatar_success_keeps_only_converted_results(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, 'OUTPUT_DIR', tmp_path)
    source = tmp_path / 'source.png'
    Image.new('RGB', (800, 1000), 'white').save(source)
    raw = tmp_path / 'raw.png'
    Image.new('RGB', (700, 1000), 'blue').save(raw)
    provider = SimpleNamespace(name='cloud', mock_mode=False, edit_image=lambda *_: [str(raw)])
    paths, mock = studio_generation.generate(source, '', {'category': 'avatar', 'n': 1}, provider)
    assert mock is False and len(paths) == 1
    assert source.exists() and not raw.exists()
    with Image.open(paths[0]) as output:
        assert output.size == (512, 512)
        assert output.info['dpi'] == (300, 300)
