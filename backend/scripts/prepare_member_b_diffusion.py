"""Explicitly prepare the course SD-Turbo model into backend/models/sd-turbo with SHA256 verification."""

import argparse
import hashlib
import os
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
MODEL = BACKEND / 'models/sd-turbo'
REVISION = 'b261bac6fd2cf515557d5d0707481eafa0485ec2'
MIRROR_ENDPOINT = 'https://hf-mirror.com'
FILES = [
    'model_index.json', 'scheduler/scheduler_config.json',
    'text_encoder/config.json', 'text_encoder/model.safetensors',
    'tokenizer/merges.txt', 'tokenizer/special_tokens_map.json',
    'tokenizer/tokenizer_config.json', 'tokenizer/vocab.json',
    'unet/config.json', 'unet/diffusion_pytorch_model.safetensors',
    'vae/config.json', 'vae/diffusion_pytorch_model.safetensors',
]
HASHES = {
    'text_encoder/model.safetensors':
        '67e013543d4fac905c882e2993d86a2d454ee69dc9e8f37c0c23d33a48959d15',
    'unet/diffusion_pytorch_model.safetensors':
        '438da6db739c8651ec4152341b8133d6896db452ea27afdb6b9b0344f0c40532',
    'vae/diffusion_pytorch_model.safetensors':
        '2aa1f43011b553a4cba7f37456465cdbd48aab7b54b9348b890e8058ea7683ec',
}


def _all_weights_verified() -> bool:
    for name in FILES:
        if not (MODEL / name).is_file():
            return False
    for name, expected in HASHES.items():
        with (MODEL / name).open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--mirror',
        action='store_true',
        help=f'优先使用国内镜像源 ({MIRROR_ENDPOINT}) 下载并仍执行官方 SHA256 校验',
    )
    args = parser.parse_args()

    if _all_weights_verified():
        print(f'SD-Turbo weights already prepared and SHA256 verified: {MODEL}', flush=True)
        return

    os.environ['HF_HOME'] = str(BACKEND / 'models/cache/huggingface')
    os.environ['TORCH_HOME'] = str(BACKEND / 'models/cache/torch')
    os.environ['HF_HUB_DISABLE_XET'] = '1'
    os.environ['HF_HUB_DOWNLOAD_TIMEOUT'] = '60'
    if args.mirror and not os.environ.get('HF_ENDPOINT'):
        os.environ['HF_ENDPOINT'] = MIRROR_ENDPOINT

    from huggingface_hub import snapshot_download

    endpoints = [os.environ.get('HF_ENDPOINT', '')]
    if not endpoints[0]:
        endpoints.append(MIRROR_ENDPOINT)

    last_error = None
    for endpoint in endpoints:
        if endpoint:
            os.environ['HF_ENDPOINT'] = endpoint
            print(f'Downloading {len(FILES)} SD-Turbo files via {endpoint} to {MODEL}', flush=True)
        else:
            print(f'Downloading {len(FILES)} SD-Turbo files to {MODEL}', flush=True)
        try:
            snapshot_download(
                'stabilityai/sd-turbo',
                revision=REVISION,
                local_dir=MODEL,
                allow_patterns=FILES,
                max_workers=1,
            )
            last_error = None
            break
        except Exception as exc:
            last_error = exc
            print(f'Download attempt failed ({exc}); trying fallback if available...', flush=True)
    if last_error is not None:
        raise last_error

    for name, expected in HASHES.items():
        with (MODEL / name).open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != expected:
            raise RuntimeError(f'Weight checksum failed: {name}')
        print(f'Verified sha256: {name}', flush=True)
    print(f'Model prepared: {MODEL}; LocalDiffusionProvider will auto-detect it.', flush=True)


if __name__ == '__main__':
    main()
