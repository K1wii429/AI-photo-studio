"""Explicitly prepare the course SD-Turbo model on E:, never from an API request."""

import hashlib
import os
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
MODEL = BACKEND / 'models/sd-turbo'
REVISION = 'b261bac6fd2cf515557d5d0707481eafa0485ec2'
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


def main():
    os.environ['HF_HOME'] = str(BACKEND / 'models/cache/huggingface')
    os.environ['TORCH_HOME'] = str(BACKEND / 'models/cache/torch')
    os.environ['HF_HUB_DISABLE_XET'] = '1'
    os.environ['HF_HUB_DOWNLOAD_TIMEOUT'] = '60'
    from huggingface_hub import snapshot_download
    print(f'Downloading only {len(FILES)} selected model files to {MODEL}', flush=True)
    snapshot_download('stabilityai/sd-turbo', revision=REVISION,
                      local_dir=MODEL, allow_patterns=FILES, max_workers=1)
    for name, expected in HASHES.items():
        with (MODEL / name).open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != expected:
            raise RuntimeError(f'Weight checksum failed: {name}')
        print(f'Verified sha256: {name}', flush=True)
    print(f'Model prepared: {MODEL}; production environment unchanged', flush=True)


if __name__ == '__main__':
    main()
