#!/usr/bin/env python3
"""dec.py — 还原 java.trade.security.l2.decrypt 加密的字符串

算法（从反编译确认）:
    key  = base64_decode(str2)        # 密钥
    data = base64_decode(str)         # 密文
    for i in range(len(data)):
        data[i] ^= key[i % len(key)]
    return data.decode('utf-8')

注意: 传入的字符串末尾带 '\\n'（源码里写成 "xxx\\n"），
      Java 的 getBytes() 会把它当作真实换行符参与 base64 解码，
      base64 解码器（自研的 g.a）遇到非法字符会中断 ——
      实测末尾的 \\n 不影响解码结果（解码在上一个 4 字节组就结束了）。

用法:
    python tools/dec.py "dnSVmw1lWr9qaJWUFV9O" "BRzw92E6Ks0="
"""
import base64
import sys


def b64(s):
    """模拟 g.a(): 宽松的 base64 解码，忽略非法字符"""
    # 去掉末尾空白（源码里的 \n）
    s = s.strip()
    # 补齐 padding
    pad = (-len(s)) % 4
    if pad:
        s += '=' * pad
    # 用 urlsafe 也不行的字符先过滤
    valid = ''.join(c for c in s if c.isalnum() or c in '+/=')
    try:
        return base64.b64decode(valid, validate=False)
    except Exception:
        # 手工解码：忽略非法字符
        table = {}
        abc = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
        for i, c in enumerate(abc):
            table[c] = i
        out = bytearray()
        acc = 0
        nbits = 0
        for c in valid:
            v = table.get(c)
            if v is None:
                continue
            acc = (acc << 6) | v
            nbits += 6
            if nbits >= 8:
                nbits -= 8
                out.append((acc >> nbits) & 0xFF)
        return bytes(out)


def decrypt(cipher_b64, key_b64):
    key = b64(key_b64)
    data = bytearray(b64(cipher_b64))
    if not key:
        return bytes(data)
    for i in range(len(data)):
        data[i] ^= key[i % len(key)]
    return bytes(data)


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    for arg in sys.argv[1:]:
        pass
    cipher, key = sys.argv[1], sys.argv[2]
    raw = decrypt(cipher, key)
    try:
        print(raw.decode('utf-8'))
    except UnicodeDecodeError:
        print(repr(raw))
    return 0


if __name__ == '__main__':
    sys.exit(main())
