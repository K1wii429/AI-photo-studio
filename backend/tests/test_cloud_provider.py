import io
from pathlib import Path

import pytest
from PIL import Image

from app.core.config import settings
from app.providers.dashscope import DashScopeProvider, image_data


def test_webp_reference_uses_explicit_mime_on_windows(tmp_path, monkeypatch):
    import mimetypes
    source = tmp_path / 'outfit.webp'
    Image.new('RGB', (512, 512), 'white').save(source, 'WEBP')
    monkeypatch.setattr(mimetypes, 'guess_type', lambda name: ('', None))
    assert image_data(source).startswith('data:image/webp;base64,')


def test_mock_generates_requested_count(tmp_path):
    source = tmp_path / 'source.jpg'
    Image.new('RGB', (512, 512), 'white').save(source)
    paths = DashScopeProvider().edit_image(str(source), '保持身份', {'n': 3})
    assert len(paths) == 3 and len(set(paths)) == 3
    assert all(Path(p).is_file() for p in paths)


def test_real_edit_downloads_all_results(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', 'unit-test-key')
    source = tmp_path / 'face.jpg'
    Image.new('RGB', (512, 512), 'white').save(source)
    provider = DashScopeProvider()
    assert hasattr(provider, 'client'), '真实云端客户端尚未实现'
    captured = {}
    def request(model, messages, **parameters):
        captured.update(model=model, messages=messages, parameters=parameters)
        return {'output': {'choices': [{'message': {'content': [
            {'image': 'https://dashscope-result.oss-cn-beijing.aliyuncs.com/a.png'},
            {'image': 'https://dashscope-result.oss-cn-beijing.aliyuncs.com/b.png'},
        ]}}]}}
    monkeypatch.setattr(provider.client, 'call', request)
    def download(url):
        stream = io.BytesIO()
        Image.new('RGB', (512, 512), 'red' if 'a.png' in url else 'blue').save(stream, 'PNG')
        return stream.getvalue()
    monkeypatch.setattr(provider.client, 'download', download)
    paths = provider.edit_image(str(source), '职业形象', {'n': 2, 'consent': True})
    assert len(paths) == 2
    assert captured['parameters']['n'] == 2
    assert captured['messages'][0]['content'][0]['image'].startswith('data:image/')
    assert captured['messages'][0]['content'][-1]['text'] == '职业形象'
    assert Image.open(paths[0]).getpixel((0, 0)) != Image.open(paths[1]).getpixel((0, 0))


def test_edit_falls_back_only_when_primary_model_is_unavailable(monkeypatch, tmp_path):
    from app.providers.cloud_client import ModelUnavailableError

    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', 'unit-test-key')
    source = tmp_path / 'face.jpg'
    Image.new('RGB', (512, 512), 'white').save(source)
    provider = DashScopeProvider()
    calls = []

    def request(model, messages, **parameters):
        calls.append(model)
        if model == provider.edit_model:
            raise ModelUnavailableError('model unavailable')
        return {'output': {'choices': [{'message': {'content': [
            {'image': 'https://dashscope-result.oss-cn-beijing.aliyuncs.com/a.png'},
        ]}}]}}

    image = io.BytesIO()
    Image.new('RGB', (512, 512), 'blue').save(image, 'PNG')
    monkeypatch.setattr(provider.client, 'call', request)
    monkeypatch.setattr(provider.client, 'download', lambda _: image.getvalue())
    paths = provider.edit_image(str(source), '职业形象', {'n': 1, 'consent': True})
    assert len(paths) == 1
    assert calls == [settings.QWEN_IMAGE_EDIT_MODEL, settings.QWEN_IMAGE_FALLBACK_MODEL]
    assert provider.last_edit_model == settings.QWEN_IMAGE_FALLBACK_MODEL

    calls.clear()
    monkeypatch.setattr(provider.client, 'call', lambda *a, **kw: (_ for _ in ()).throw(
        ValueError('云端连接异常')))
    with pytest.raises(ValueError, match='云端连接异常'):
        provider.edit_image(str(source), '职业形象', {'n': 1, 'consent': True})


def test_real_rejects_missing_consent_without_network(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', 'unit-test-key')
    source = tmp_path / 'face.jpg'
    Image.new('RGB', (512, 512)).save(source)
    with pytest.raises(ValueError, match='授权'):
        DashScopeProvider().edit_image(str(source), 'edit', {'n': 1})


def test_quality_json_validation(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', 'unit-test-key')
    provider = DashScopeProvider()
    assert hasattr(provider, 'client'), '真实云端客户端尚未实现'
    source = tmp_path / 'face.jpg'
    Image.new('RGB', (512, 512)).save(source)
    response = {'output': {'choices': [{'message': {'content': [{'text':
        '```json\n{"passed":false,"face_count":2,"issues":["多人"]}\n```'}]}}]}}
    monkeypatch.setattr(provider.client, 'call', lambda *a, **kw: response)
    assert provider.check_quality(str(source), consent=True) == {
        'passed': False, 'face_count': 2, 'issues': ['多人'], 'mock': False,
    }
    response['output']['choices'][0]['message']['content'][0]['text'] = '{"passed":"yes"}'
    with pytest.raises(ValueError):
        provider.check_quality(str(source), consent=True)


def test_client_retries_only_explicit_transient_errors(monkeypatch, tmp_path):
    import importlib.util
    assert importlib.util.find_spec('app.providers.cloud_client'), '云端请求控制尚未实现'
    from app.providers.cloud_client import CloudClient
    monkeypatch.setattr(settings, 'CLOUD_QUOTA_DB', tmp_path / 'quota.db')
    monkeypatch.setattr(settings, 'CLOUD_DAILY_LIMIT', 3)
    client = CloudClient('unit-test-key')
    calls = []
    def send(*args, **kwargs):
        calls.append(1)
        return {'status_code': 429} if len(calls) == 1 else {'status_code': 200, 'output': {}}
    monkeypatch.setattr(client, '_send', send)
    monkeypatch.setattr('app.providers.cloud_client.time.sleep', lambda n: None)
    assert client.call('edit', [], n=1)['output'] == {}
    assert len(calls) == 2
    monkeypatch.setattr(client, '_send', lambda *a, **kw: {'status_code': 401})
    with pytest.raises(ValueError, match='认证'):
        client.call('edit', [], n=1)
    with pytest.raises(ValueError, match='上限'):
        client.call('edit', [], n=1)


def test_client_does_not_repeat_unknown_timeout(monkeypatch, tmp_path):
    import importlib.util
    assert importlib.util.find_spec('app.providers.cloud_client'), '云端请求控制尚未实现'
    from app.providers.cloud_client import CloudClient
    monkeypatch.setattr(settings, 'CLOUD_QUOTA_DB', tmp_path / 'quota.db')
    client = CloudClient('unit-test-key')
    calls = []
    def send(*a, **kw):
        calls.append(1)
        raise TimeoutError('sensitive vendor details')
    monkeypatch.setattr(client, '_send', send)
    with pytest.raises(ValueError, match='结果未知') as error:
        client.call('edit', [], n=1)
    assert len(calls) == 1 and 'sensitive' not in str(error.value)


def test_wire_request_has_bounded_timeout_and_parameters(monkeypatch):
    from app.providers.cloud_client import CloudClient
    captured = {}
    import httpx
    def post(url, **kwargs):
        captured.update(url=url, **kwargs)
        return httpx.Response(200, json={'output': {'choices': []}})
    monkeypatch.setattr('app.providers.cloud_client.httpx.post', post)
    CloudClient('unit-test-key')._send('qwen-image-edit-plus',
                                      [{'role': 'user', 'content': [{'text': '编辑'}]}], n=2)
    assert captured['json']['parameters']['n'] == 2
    assert captured['timeout'] == settings.CLOUD_TIMEOUT
    assert captured['headers']['Authorization'] == 'Bearer unit-test-key'
    assert captured['url'].endswith('/services/aigc/multimodal-generation/generation')


def test_model_missing_has_actionable_error(monkeypatch, tmp_path):
    import httpx

    from app.providers.cloud_client import CloudClient

    monkeypatch.setattr(settings, 'CLOUD_QUOTA_DB', tmp_path / 'quota.db')
    monkeypatch.setattr('app.providers.cloud_client.httpx.post',
                        lambda *a, **kw: httpx.Response(404, json={
                            'code': 'InvalidParameter', 'message': 'Model not exist.'
                        }))
    with pytest.raises(ValueError, match='模型当前不可调用'):
        CloudClient('unit-test-key').call('qwen-image-edit-plus', [])


def test_demo_refuses_mock_as_real_validation(capsys, monkeypatch):
    import importlib.util
    assert importlib.util.find_spec('app.providers.cloud_demo'), '真实云端演示命令尚未实现'
    from app.providers.cloud_demo import main
    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', '')
    assert main(['text', '--prompt', '职业照摄影棚']) == 2
    assert '未配置' in capsys.readouterr().out


def test_concurrent_budget_cannot_exceed_daily_limit(monkeypatch, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from app.providers.cloud_client import CloudClient
    monkeypatch.setattr(settings, 'CLOUD_QUOTA_DB', tmp_path / 'concurrent.db')
    monkeypatch.setattr(settings, 'CLOUD_DAILY_LIMIT', 3)
    client = CloudClient('unit-test-key')
    monkeypatch.setattr(client, '_send', lambda *a, **kw: {'status_code': 200})
    def call(_):
        try:
            client.call('model', [], n=1)
            return True
        except ValueError:
            return False
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(call, range(8))) == 3


@pytest.mark.parametrize('url', ['http://localhost/a.png', 'https://127.0.0.1/a.png',
                                'https://example.com/a.png', 'https://dashscope-result.evil.com/a'])
def test_download_refuses_untrusted_destination(url):
    from app.providers.cloud_client import CloudClient
    with pytest.raises(ValueError, match='不受信任'):
        CloudClient('unit-test-key').download(url)


@pytest.mark.parametrize('host', ['dashscope-0484.oss-accelerate.aliyuncs.com',
                                 'dashscope-a717.oss-accelerate.aliyuncs.com',
                                 'dashscope-7c2c.oss-cn-beijing.aliyuncs.com'])
def test_download_accepts_verified_dashscope_accelerated_host(monkeypatch, host):
    from contextlib import contextmanager

    from app.providers.cloud_client import CloudClient

    @contextmanager
    def stream(method, url, **kwargs):
        assert method == 'GET'
        assert url == 'https://' + host + '/result.png'
        assert kwargs['follow_redirects'] is False
        class Response:
            def raise_for_status(self):
                pass

            def iter_bytes(self):
                yield b'verified-image-bytes'
        yield Response()

    monkeypatch.setattr('app.providers.cloud_client.httpx.stream', stream)
    assert CloudClient('unit-test-key').download(
        'https://' + host + '/result.png') == b'verified-image-bytes'
    with pytest.raises(ValueError, match='不受信任'):
        CloudClient('unit-test-key').download(
            'https://dashscope-0484.oss-accelerate.aliyuncs.com.evil.test/result.png')


@pytest.mark.parametrize('url', [
    'https://dashscope-a717.oss-accelerate.aliyuncs.com.evil.test/result.png',
    'https://dashscope-a717.oss-cn-beijing.aliyuncs.com.evil.test/result.png',
    'https://dashscope-a717.oss-accelerate.aliyuncs.com:8443/result.png',
    'http://dashscope-a717.oss-accelerate.aliyuncs.com/result.png',
    'https://user@dashscope-a717.oss-accelerate.aliyuncs.com/result.png',
    'https://dashscope-result.not-oss.aliyuncs.com/result.png',
])
def test_download_rejects_spoofed_or_unsafe_oss_address(url):
    from app.providers.cloud_client import CloudClient
    with pytest.raises(ValueError, match='不受信任'):
        CloudClient('unit-test-key').download(url)


def test_template_edit_assigns_identity_and_style_to_ordered_images(monkeypatch, tmp_path):
    from app.providers.dashscope import image_data
    monkeypatch.setattr(settings, 'DASHSCOPE_API_KEY', 'unit-test-key')
    monkeypatch.setattr(settings, 'TEMPLATE_DIR', tmp_path / 'templates')
    settings.TEMPLATE_DIR.mkdir()
    source = tmp_path / 'person.png'
    template = settings.TEMPLATE_DIR / 'style.png'
    Image.new('RGB', (512, 512), 'red').save(source)
    Image.new('RGB', (512, 512), 'blue').save(template)
    provider = DashScopeProvider()
    captured = {}
    def request(model, messages, **parameters):
        captured.update(messages=messages)
        return {}
    monkeypatch.setattr(provider.client, 'call', request)
    monkeypatch.setattr(provider, '_images', lambda response, expected: [])
    provider.edit_image(str(source), '生成职业照',
                        {'consent': True, 'template_image': str(template)})
    message = captured['messages'][0]
    assert message['role'] == 'user'
    assert message['content'][0]['image'] == image_data(source)
    assert message['content'][1]['image'] == image_data(template)
    text = message['content'][2]['text']
    assert '图1' in text and '图2' in text
    assert '不得采用图2人物' in text and '年龄' in text
    assert '生成职业照' in text
