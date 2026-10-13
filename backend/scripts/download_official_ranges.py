"""Explicit resumable range download, with strict byte ranges and official SHA256."""

import argparse
import hashlib
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    parser.add_argument('--size', type=int, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--chunk-mb', type=int, default=4)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.is_file():
        with args.output.open('rb') as stream:
            existing_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
        if args.output.stat().st_size == args.size and existing_hash == args.sha256:
            print(f'Already verified: {args.output}', flush=True)
            return
        raise RuntimeError('Existing destination differs from official size/hash; refusing overwrite')
    parts = args.output.with_suffix(args.output.suffix + '.parts')
    parts.mkdir(exist_ok=True)
    chunk = args.chunk_mb * 1024 * 1024
    ranges = [(index, start, min(args.size - 1, start + chunk - 1))
              for index, start in enumerate(range(0, args.size, chunk))]

    def download(item):
        index, start, end = item
        target = parts / f'{index:06d}'
        if target.is_file() and target.stat().st_size == end - start + 1:
            return index, True
        request = urllib.request.Request(args.url, headers={
            'Range': f'bytes={start}-{end}', 'Cache-Control': 'no-cache',
            'User-Agent': 'pip/23.2.1',
        })
        with urllib.request.urlopen(request, timeout=60) as response:
            content_range = response.headers.get('Content-Range', '')
            match = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)', content_range)
            if response.status != 206 or not match or tuple(map(int, match.groups())) != (
                start, end, args.size
            ):
                raise RuntimeError(f'Unexpected range response: {response.status} {content_range}')
            if int(response.headers.get('Content-Length', end - start + 1)) != end - start + 1:
                raise RuntimeError('Content-Length differs from expected range')
            temporary = target.with_suffix('.incomplete')
            with temporary.open('wb') as stream:
                while data := response.read(1024 * 1024):
                    stream.write(data)
            if temporary.stat().st_size != end - start + 1:
                raise RuntimeError('Range download ended with unexpected byte count')
            temporary.replace(target)
        return index, False

    print(f'{len(ranges)} ranges, total {args.size} bytes, {args.workers} workers', flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(download, item) for item in ranges]
        for number, future in enumerate(as_completed(futures), 1):
            try:
                index, cached = future.result()
            except Exception:
                for remaining in futures:
                    remaining.cancel()
                raise
            print(f'{number}/{len(ranges)} range {index}: {"cached" if cached else "downloaded"}',
                  flush=True)
    temporary = args.output.with_suffix(args.output.suffix + '.incomplete')
    digest = hashlib.sha256()
    with temporary.open('wb') as output:
        for index, _, _ in ranges:
            with (parts / f'{index:06d}').open('rb') as stream:
                while data := stream.read(1024 * 1024):
                    digest.update(data)
                    output.write(data)
    if temporary.stat().st_size != args.size or digest.hexdigest() != args.sha256:
        raise RuntimeError('Final file size or official SHA256 mismatch; partial files preserved')
    temporary.replace(args.output)
    print(f'Verified {args.output}: sha256={digest.hexdigest()}', flush=True)


if __name__ == '__main__':
    main()
