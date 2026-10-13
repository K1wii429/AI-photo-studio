"""Run real offline SD-Turbo text/img2img checks through the production provider."""

import argparse
import gc
import hashlib
import json
import os
import threading
import time
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
from PIL import Image

from app.core.config import settings
from app.providers.local_diffusion import _PIPELINES, LocalDiffusionProvider
from app.services.imaging import prepare_matting_runtime


def record(path, elapsed):
    with Image.open(path) as image:
        pixels = np.asarray(image.convert('RGB'), dtype=np.float32)
        size, dpi = image.size, image.info.get('dpi')
    assert size == (512, 512), size
    assert np.isfinite(pixels).all() and pixels.std() > 5, 'Blank or nonfinite output'
    return {'path': str(path), 'size': size, 'dpi': dpi, 'seconds': round(elapsed, 3),
            'pixel_std': float(pixels.std()),
            'sha256': hashlib.sha256(Path(path).read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--threads', type=int, default=8)
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[1]
    os.environ['HF_HOME'] = str(backend / 'models/cache/huggingface')
    os.environ['TORCH_HOME'] = str(backend / 'models/cache/torch')
    os.environ['HF_HUB_OFFLINE'] = '1'
    import psutil
    prepare_matting_runtime()
    import torch
    torch.set_num_threads(args.threads)
    memory_before = psutil.Process().memory_info().rss
    available_before = psutil.virtual_memory().available
    sampled = {'rss_peak': memory_before, 'available_ram_min': available_before}
    monitor_stop = threading.Event()
    def monitor():
        while not monitor_stop.wait(.2):
            sampled['rss_peak'] = max(sampled['rss_peak'], psutil.Process().memory_info().rss)
            sampled['available_ram_min'] = min(sampled['available_ram_min'],
                                               psutil.virtual_memory().available)
    monitor_thread = threading.Thread(target=monitor, daemon=True)
    monitor_thread.start()
    settings.LOCAL_DIFFUSION_MODEL = str(args.model.resolve())
    settings.LOCAL_DIFFUSION_DEVICE = 'cpu'
    provider = LocalDiffusionProvider()
    if provider.mock_mode:
        raise RuntimeError('Real inference dependencies or complete local weights are missing')
    destination = settings.OUTPUT_DIR / 'memberB-diffusion-qa'
    destination.mkdir(exist_ok=True)
    started = time.perf_counter()
    print('text-to-image: loading local CPU weights and running one step', flush=True)
    text = provider.text_to_image(
        'Professional studio portrait of a fictional adult Chinese woman, white blouse, '
        'natural skin texture, soft lighting, plain grey background, front view',
        {'size': 512, 'steps': 1, 'n': 1},
    )
    assert len(text) == 1
    text_path = destination / 'text.png'
    Path(text[0]).replace(text_path)
    text_record = record(text_path, time.perf_counter() - started)
    print(f"text-to-image complete: {text_record['seconds']}s", flush=True)
    text_pipeline = provider._pipeline('txt2img')
    image_pipeline = provider._pipeline('img2img')
    shared = {name: getattr(text_pipeline, name) is getattr(image_pipeline, name)
              for name in ('unet', 'vae', 'text_encoder')}
    assert all(shared.values()), 'Production pipelines duplicated weight components'
    memory_after_text = psutil.Process().memory_info().rss
    started = time.perf_counter()
    print('image-to-image: loading local CPU weights, strength=.5, two scheduled/one effective step',
          flush=True)
    edited = provider.edit_image(
        str(text_path), 'Professional studio portrait of an adult Chinese woman, '
        'warm golden studio lighting, beige background, natural skin texture',
        {'strength': 0.5, 'steps': 2, 'n': 1},
    )
    assert len(edited) == 1
    edited_path = destination / 'img2img.png'
    Path(edited[0]).replace(edited_path)
    edit_record = record(edited_path, time.perf_counter() - started)
    with Image.open(text_path) as a, Image.open(edited_path) as b:
        diff = np.asarray(a.convert('RGB'), dtype=np.float32) - np.asarray(
            b.convert('RGB'), dtype=np.float32)
    edit_record['source_rms_difference'] = float(np.sqrt(np.mean(diff ** 2)))
    assert edit_record['source_rms_difference'] > 3, 'Img2img output did not materially change'
    memory_after_image = psutil.Process().memory_info().rss
    monitor_stop.set()
    monitor_thread.join(timeout=1)
    _PIPELINES.clear()
    gc.collect()
    report = {'verified_at': datetime.now(UTC).isoformat(), 'mock': False,
              'model': str(args.model.resolve()), 'device': 'cpu', 'torch': torch.__version__,
              'threads': args.threads, 'text_to_image': text_record, 'image_to_image': edit_record,
              'shared_components': shared, 'rss_after_text': memory_after_text,
              'rss_after_image': memory_after_image,
              'rss_before': memory_before, 'available_ram_before': available_before,
              'available_ram_after': psutil.virtual_memory().available,
              **sampled,
              'scope': 'Runtime/nonblank/pixel-change checks; visual quality reviewed separately. '
                       'Identity preservation and production portrait quality are not proven.'}
    evidence = Path(__file__).resolve().parents[2] / 'docs/verification/studentC'
    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / f'{date.today().isoformat()}-b-local-diffusion.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
