#!/usr/bin/env python3
"""cardtest.py — 对「菜鸟云验证」端点做只读探测并解密响应

协议（从 s0.java 完整还原）:

  POST https://shell.yunzhuru.cn/shell.php?version=166&appid=62997
  Content-Type: application/x-www-form-urlencoded

  body（顺序固定）:
    package=<包名>
    &version_name=<版本名>
    &version_code=<版本号>
    &appid=62997
    &appkey=10961
    &key=<卡密>
    &did=<设备ID>
    &system_dns_ip=<hostAddress>
    &shell_version=166
    &brand=<Build.BRAND>
    &model=<Build.MODEL>
    &android_version=<Build.VERSION.RELEASE>
    &sdk_int=<Build.VERSION.SDK_INT>
    &abi=<SUPPORTED_ABIS joined by ",">

  响应:
    Base64 → 前 16 字节 = IV，剩余 = 密文
    AES/CBC/PKCS5Padding，key = "1234567890abcdef"
    → JSON

用法:
    python tools/cardtest.py                    # 测试卡密
    python tools/cardtest.py ABCD-1234-EFGH     # 指定卡密
"""
import base64
import hashlib
import json
import sys
import urllib.parse
import urllib.request

APPID = '62997'
APPKEY = '10961'
SHELL_VER = '166'
PKG = 'com.example.lieying'
AES_KEY = b'1234567890abcdef'

HOSTS = [
    'https://shell.yunzhuru.cn/shell.php?version=166&appid=62997',
    'https://shell.yunzhuru.com/shell.php?version=166&appid=62997',
]

DEVICE = {
    'brand': 'Xiaomi',
    'model': 'M2012K11AC',
    'android_version': '13',
    'sdk_int': '33',
    'abi': 'arm64-v8a',
}


def aes_decrypt(b64_text):
    """Base64 -> [16B IV][ciphertext] -> AES/CBC/PKCS5"""
    try:
        from Crypto.Cipher import AES
    except ImportError:
        return None, 'pycryptodome not installed'
    raw = base64.b64decode(b64_text)
    if len(raw) < 32:
        return None, 'too short (%d B)' % len(raw)
    iv, ct = raw[:16], raw[16:]
    if len(ct) % 16:
        return None, 'ciphertext not block-aligned (%d B)' % len(ct)
    c = AES.new(AES_KEY, AES.MODE_CBC, iv)
    pt = c.decrypt(ct)
    # PKCS5/7 unpad
    pad = pt[-1]
    if 0 < pad <= 16 and pt[-pad:] == bytes([pad]) * pad:
        pt = pt[:-pad]
    return pt, None


def build_body(card, did):
    parts = [
        ('package', PKG),
        ('version_name', '1.0'),
        ('version_code', '60'),
        ('appid', APPID),
        ('appkey', APPKEY),
        ('key', card),
        ('did', did),
        ('system_dns_ip', ''),
        ('shell_version', SHELL_VER),
        ('brand', DEVICE['brand']),
        ('model', DEVICE['model']),
        ('android_version', DEVICE['android_version']),
        ('sdk_int', DEVICE['sdk_int']),
        ('abi', DEVICE['abi']),
    ]
    return '&'.join('%s=%s' % (k, urllib.parse.quote(str(v), safe='')) for k, v in parts)


def post(url, body, timeout=15):
    req = urllib.request.Request(
        url,
        data=body.encode('utf-8'),
        headers={
            'Content-Type': 'application/x-www-form-urlencoded',
            'User-Agent': 'okhttp/4.12.0',
        },
        method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode('utf-8', 'replace')


def main():
    card = sys.argv[1] if len(sys.argv) > 1 else 'TEST-0000-0000'
    did = hashlib.md5(PKG.encode()).hexdigest()[:16]
    body = build_body(card, did)

    print('card = %r' % card)
    print('POST body:')
    for seg in body.split('&'):
        print('   ' + seg)
    print()

    for url in HOSTS:
        print('=== %s ===' % url)
        try:
            code, text = post(url, body)
            print('  HTTP %s   body %d B' % (code, len(text)))
            pt, err = aes_decrypt(text)
            if err:
                print('  decrypt FAIL: %s' % err)
                print('  raw head: %s' % text[:120])
            else:
                s = pt.decode('utf-8', 'replace')
                print('  decrypted %d B:' % len(pt))
                try:
                    j = json.loads(s)
                    print(json.dumps(j, ensure_ascii=False, indent=2)[:2000])
                except Exception:
                    print('  ' + s[:1500])
        except Exception as e:
            print('  FAIL: %s' % e)
        print()
    return 0


if __name__ == '__main__':
    sys.exit(main())
