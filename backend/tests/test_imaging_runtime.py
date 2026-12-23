import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.skipif(sys.platform != 'win32' or not importlib.util.find_spec('onnxruntime'),
                    reason='仅在安装了 ONNX Runtime 的 Windows 环境验证 DLL 加载')
def test_windows_runtime_preload_allows_onnx_import():
    script = ('from app.services.imaging import prepare_matting_runtime; '
              'prepare_matting_runtime(); import onnxruntime; print(onnxruntime.__version__)')
    result = subprocess.run([sys.executable, '-c', script], cwd=Path(__file__).parents[1],
                            capture_output=True,
                            text=True, encoding='utf-8', errors='replace', timeout=20)
    assert result.returncode == 0, result.stderr[-500:]


@pytest.mark.skipif(sys.platform != 'win32'
                    or not importlib.util.find_spec('onnxruntime')
                    or not importlib.util.find_spec('torch')
                    or not importlib.util.find_spec('diffusers'),
                    reason='Requires the optional Windows ONNX/PyTorch/diffusers runtime')
def test_diffusion_cold_start_can_import_onnx_after_torch():
    script = ('from app.providers.local_diffusion import diffusion_available; '
              'assert diffusion_available(); import onnxruntime; '
              'print(onnxruntime.__version__)')
    # DLL compatibility is the assertion here, not cold-start performance.
    # Optional ML imports took 54s on a busy Windows host; retain a bounded
    # wait without treating normal startup under load as a DLL failure.
    result = subprocess.run([sys.executable, '-c', script], cwd=Path(__file__).parents[1],
                            capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=120)
    assert result.returncode == 0, result.stderr[-800:]
