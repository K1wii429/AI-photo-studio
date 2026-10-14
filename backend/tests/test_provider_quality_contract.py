import pytest

from app.providers.dashscope import DashScopeProvider
from app.providers.local_diffusion import LocalDiffusionProvider


@pytest.mark.parametrize('provider_type', [DashScopeProvider, LocalDiffusionProvider])
def test_common_quality_caller_can_pass_explicit_consent(provider_type, tmp_path):
    provider = provider_type()
    result = provider.check_quality(str(tmp_path / 'unused-in-mock.jpg'), consent=True)
    assert result['mock'] is True  # No real service is configured in these isolated tests.
    assert isinstance(result['passed'], bool)
    assert isinstance(result['face_count'], int)
    assert isinstance(result['issues'], list)
