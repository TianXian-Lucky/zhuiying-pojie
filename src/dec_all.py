#!/usr/bin/env python3
"""dec_all.py — 批量还原所有 l2.decrypt(a, b) 调用

从反编译出的 .java 里用正则抓 l2.decrypt("A\n", "B\n")，
全部解密，按类/文件分组输出，并把结果写成 decrypted.json。

用法:
    python tools/dec_all.py out_real/sources
    python tools/dec_all.py out_real/sources --grep http
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dec import decrypt  # noqa

PAT = re.compile(r'l2\.decrypt\(\s*"((?:[^"\\]|\\.)*)"\s*,\s*"((?:[^"\\]|\\.)*)"\s*\)')


def unescape_java(s):
    """处理源码里残留的 \n 转义"""
    return s.replace('\\n', '\n').replace('\\"', '"').replace('\\\\', '\\')


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    root = sys.argv[1]
    needle = None
    if '--grep' in sys.argv:
        needle = sys.argv[sys.argv.index('--grep') + 1].lower()

    results = []
    seen = set()
    for dp, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith('.java'):
                continue
            p = os.path.join(dp, f)
            try:
                src = open(p, encoding='utf-8', errors='replace').read()
            except Exception:
                continue
            for m in PAT.finditer(src):
                a = unescape_java(m.group(1))
                b = unescape_java(m.group(2))
                try:
                    plain = decrypt(a, b).decode('utf-8')
                except Exception:
                    continue
                key = (a, b, plain)
                if key in seen:
                    continue
                seen.add(key)
                results.append({
                    'file': os.path.relpath(p, root),
                    'cipher': a,
                    'key': b,
                    'plain': plain,
                })

    if needle:
        results = [r for r in results if needle in r['plain'].lower()]

    # 分组打印
    byfile = {}
    for r in results:
        byfile.setdefault(r['file'], []).append(r)
    for f in sorted(byfile):
        print('=== %s (%d) ===' % (f, len(byfile[f])))
        for r in byfile[f]:
            pl = r['plain']
            show = pl if len(pl) <= 120 else pl[:117] + '...'
            print('   %s' % show.replace('\n', '\\n'))

    json.dump(results, open('decrypted.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n%d unique strings -> decrypted.json' % len(results))
    return 0


if __name__ == '__main__':
    sys.exit(main())
