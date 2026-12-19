#!/usr/bin/env python3
"""make_fake_html.py — 把卡密页 HTML 的验证函数改成直接成功

原理:
    原 startVerification() 调 Android.verifyCardKey2(...) 发网络请求，
    回调 window.onCardVerified(success, statusCode, body, headers)。
    判定: const passed = Boolean(success) && body === "ok";
    passed 时: writeSP("kami", card) + close("{#id#}") → 进入主界面。

    改版直接调 window.onCardVerified(true, 200, "ok", "") → passed = true。

实现要点:
    只替换 startVerification 函数体（从 "function startVerification(" 到
    紧随其后第一个缩进为 8 空格的 "}"），保留后面所有代码原样不动。

用法:
    python tools/make_fake_html.py dump/card_page.html [out.html]
"""
import sys

CLEAN_START = '''function startVerification() {
          if (isVerifying) return;

          const card = cardKey.value.trim();
          if (card.length < 1 || card.length > 32) {
            keyField.classList.add("has-error");
            fieldMessage.textContent = "请输入 1—32 位卡密";
            return;
          }

          pendingCard = card;
          setVerifying(true);
          setTimeout(function () {
            window.onCardVerified(true, 200, "ok", "卡密剩余999天");
          }, 250);
        }'''


def find_func_end(html, start):
    """返回函数闭合 } 之后的位置（不含换行）"""
    lines = html[start:].split('\n')
    pos = start
    for idx, ln in enumerate(lines):
        if idx > 0 and ln == '        }':
            return pos + len(ln)
        pos += len(ln) + 1
    return -1


def patch(html):
    i = html.find('function startVerification(')
    if i < 0:
        raise SystemExit('startVerification() not found')
    end = find_func_end(html, i)
    if end < 0:
        raise SystemExit('end of startVerification not found')
    out = html[:i] + CLEAN_START + html[end:]
    return out


def verify(out):
    checks = []
    checks.append(('direct onCardVerified call',
                   'window.onCardVerified(true, 200, "ok"' in out))
    i = out.find('function startVerification(')
    seg = out[i:i + 900]
    checks.append(('no verifyCardKey2 network call',
                   'androidApi("verifyCardKey2")' not in seg))
    checks.append(('no stray code fragment', '`);' not in seg))
    checks.append(('onCardVerified handler intact',
                   'window.onCardVerified = function' in out))
    checks.append(('addEventListener chain intact',
                   'cardKey.addEventListener("input", updateInput);' in out))
    checks.append(('close() still called on success',
                   'callAndroid("close"' in out))
    checks.append(('writeSP kami still called',
                   'callAndroid("writeSP", "kami"' in out))
    checks.append(('restoreSavedState intact',
                   'function restoreSavedState()' in out))
    return checks


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else 'fake_card.html'
    html = open(src, encoding='utf-8').read()
    out = patch(html)
    open(dst, 'w', encoding='utf-8').write(out)
    print('in : %s (%d B)' % (src, len(html)))
    print('out: %s (%d B)' % (dst, len(out)))
    print('--- checks ---')
    ok = True
    for name, passed in verify(out):
        print('  %s %s' % ('OK  ' if passed else 'FAIL', name))
        if not passed:
            ok = False
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main())
