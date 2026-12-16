"""真实模型验收命令；不把模拟输出作为真实调用成功。"""

import argparse
import json
import time

from .dashscope import DashScopeProvider


def main(argv=None):
    parser = argparse.ArgumentParser(description='成员 C 千问真实验收（使用本地 .env）')
    parser.add_argument('action', choices=('edit', 'text', 'quality'))
    parser.add_argument('--image')
    parser.add_argument('--prompt', default='生成简洁明亮的职业人像摄影棚背景，不包含人物')
    parser.add_argument('--consent', action='store_true', help='确认本人或已获得照片上云授权')
    parser.add_argument('--n', type=int, choices=(1, 2, 3, 4), default=1)
    args = parser.parse_args(argv)
    provider = DashScopeProvider()
    if provider.mock_mode:
        print(f'未配置 {provider.provider} 密钥，无法完成真实模型验收。请在本地 .env 配置。')
        return 2
    if args.action != 'text' and (not args.image or not args.consent):
        print('图片编辑/质检必须提供 --image 和 --consent，确认照片上云授权。')
        return 2
    start = time.monotonic()
    try:
        if args.action == 'edit':
            result = provider.edit_image(args.image, args.prompt, {'n': args.n, 'consent': True})
            model = provider.last_edit_model
        elif args.action == 'text':
            result = provider.text_to_image(args.prompt, {'n': args.n})
            model = provider.t2i_model
        else:
            result = provider.check_quality(args.image, consent=True)
            model = provider.vl_model
    except ValueError as error:
        print(f'真实验收未通过：{error}')
        return 1
    print(json.dumps({'action': args.action, 'model': model, 'mock': False,
                      'seconds': round(time.monotonic() - start, 2), 'result': result},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
