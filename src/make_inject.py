#!/usr/bin/env python3
"""make_inject.py — 生成 adb 注入备份 data/inject.ab

内容（tar -> zlib -> ab 头）:
  apps/com.example.lieying/_manifest           BackuMANIFEST（含原 APK 证书签名）
  apps/com.example.lieying/sp/shell_config.xml 清空弹窗/关闭所有 kill 标志的配置
  apps/com.example.lieying/sp/shell_protected.xml  last_url_index=4（强制先走明文 HTTP 地址池）

输入: data/real_shell_resp.json  真实响应
      data/shell_config.xml      设备上原始 shared_prefs/shell_config.xml 模板
      data/cert_orig.der         原 APK 签名证书 DER
输出: data/inject.ab
"""
import os, io, re, json, base64, tarfile, zlib
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
pkg = 'com.example.lieying'
AES_KEY = b'1234567890abcdef'

# 1. 干净配置 JSON
cfg = json.load(open(os.path.join(DATA, 'real_shell_resp.json'), encoding='utf-8'))
for k in ('popups','imagepopups','htmlpopups','inputpopups','Messagepopups',
          'black_package_list','new_black_package_list','blackActivities'):
    cfg[k] = []
for k in ('enablePopups','enableImagePopups','enablehtmlPopups','enableinputPopups',
          'enableMessagePopups','black_package','disable','offline','debug','websocket',
          'enableHook'):
    cfg[k] = False
cfg['keystate'] = 'key正常'
for k in ('ban_Root','ban_Xposed','ban_Emulator','ban_VirtualApp','ban_DualApp'):
    cfg[k] = False
body = json.dumps(cfg, ensure_ascii=False, separators=(',',':')).encode('utf-8')
iv = bytes(range(16))
ct = AES.new(AES_KEY, AES.MODE_CBC, iv).encrypt(pad(body, 16))
enc = base64.b64encode(iv + ct).decode('ascii')

# 2. 写进 shell_config.xml 模板
xml = open(os.path.join(DATA, 'shell_config.xml'), encoding='utf-8').read()
new_xml = re.sub(r'(<string name="config">).*?(</string>)',
                 lambda m: m.group(1) + enc + m.group(2), xml, flags=re.S)

# 3. shell_protected.xml: 先走 http 地址池（index 4）
sp_protected = ("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n"
                "    <int name=\"last_url_index\" value=\"4\" />\n"
                "    <string name=\"last_url_source\">post</string>\n</map>\n")

# 4. _manifest（BackupManager v1 格式）
cert_der = open(os.path.join(DATA, 'cert_orig.der'), 'rb').read()
sig_hex = cert_der.hex().upper()
assert len(sig_hex) == 1676, len(sig_hex)
manifest = '\n'.join(['1', pkg, '60', '29', '', '0', '1', sig_hex]) + '\n'

# 5. tar + ab
tar_buf = io.BytesIO()
tf = tarfile.open(fileobj=tar_buf, mode='w', format=tarfile.USTAR_FORMAT)
def add(name, data, mode=0o600):
    ti = tarfile.TarInfo(name)
    ti.size = len(data); ti.mode = mode; ti.mtime = 0
    ti.uid = 0; ti.gid = 0; ti.uname = ''; ti.gname = ''
    ti.type = tarfile.REGTYPE
    tf.addfile(ti, io.BytesIO(data))
add('apps/%s/_manifest' % pkg, manifest.encode('ascii'))
add('apps/%s/sp/shell_config.xml' % pkg, new_xml.encode('utf-8'))
add('apps/%s/sp/shell_protected.xml' % pkg, sp_protected.encode('utf-8'))
tf.close()
ab = b'ANDROID BACKUP\n5\n1\nnone\n' + zlib.compress(tar_buf.getvalue())
open(os.path.join(DATA, 'inject.ab'), 'wb').write(ab)
print('inject.ab %d B (manifest %d, cfg %d, sp %d)' %
      (len(ab), len(manifest), len(new_xml), len(sp_protected)))
