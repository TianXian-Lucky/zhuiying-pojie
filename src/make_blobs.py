#!/usr/bin/env python3
"""make_blobs.py — 生成下发配置 blob（AES-128-CBC，key 硬编码 1234567890abcdef）

输入: data/real_shell_resp.json  真实服务端响应（data/shell.php 的 JSON）
       data/fake_card.html       改造后的卡密页 HTML
输出: data/blob_card.txt         card 模式（含 htmlpopups）
      data/blob_nopopup.txt       nopopup 模式（无弹窗）

响应格式: Base64( IV[16] + AES-CBC-PKCS5(JSON) )
IV 随机 → 每次生成的 blob 字节不同，解密后的 JSON 内容等价。
"""
import os, json, base64
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
AES_KEY = b'1234567890abcdef'

cfg = json.load(open(os.path.join(DATA, 'real_shell_resp.json'), encoding='utf-8'))
clears = ('popups','imagepopups','htmlpopups','inputpopups','Messagepopups',
          'black_package_list','new_black_package_list','blackActivities',
          'kill_type','popup_keywords','popup_newkeywords','popup_type','replace',
          'sp_put','sp_get','sp','dex_list','newactivity','view')
for k in clears:
    if isinstance(cfg.get(k), list):
        cfg[k] = []
for k in ('enablePopups','enableImagePopups','enablehtmlPopups','enableinputPopups',
          'enableMessagePopups','black_package','disable','offline','debug','websocket',
          'enableHook','screen_priority','enable_popup_kill_all','enable_popup_keywords',
          'enable_sp_put','enable_sp_get','enable_sp','enabledex'):
    cfg[k] = False
cfg['keystate'] = 'key正常'
for k in ('ban_Root','ban_Xposed','ban_Emulator','ban_VirtualApp','ban_DualApp'):
    cfg[k] = False

def enc(obj):
    pt = json.dumps(obj, ensure_ascii=False, separators=(',',':')).encode('utf-8')
    iv = os.urandom(16)
    ct = AES.new(AES_KEY, AES.MODE_CBC, iv).encrypt(pad(pt, 16))
    return base64.b64encode(iv + ct).decode('ascii')

b1 = enc(dict(cfg))
open(os.path.join(DATA, 'blob_nopopup.txt'), 'w', encoding='utf-8').write(b1)

card = dict(cfg)
html = open(os.path.join(DATA, 'fake_card.html'), encoding='utf-8').read()
card['enablehtmlPopups'] = True
card['htmlpopups'] = [{'id': '32487', 'enable': True, 'other': [], 'lock': True,
                       'white_list': [], 'black_list': [], 'html': html}]
b2 = enc(card)
open(os.path.join(DATA, 'blob_card.txt'), 'w', encoding='utf-8').write(b2)

# 回读校验
def dec(b64):
    raw = base64.b64decode(b64); iv, ct = raw[:16], raw[16:]
    pt = AES.new(AES_KEY, AES.MODE_CBC, iv).decrypt(ct)
    return json.loads(pt[:-pt[-1]].decode('utf-8'))

j1, j2 = dec(b1), dec(b2)
assert j1['disable'] is False and j1['offline'] is False and j1['htmlpopups'] == []
assert j2['htmlpopups'][0]['id'] == '32487'
print('blob_nopopup %d B  blob_card %d B  (html %d chars)' % (len(b1), len(b2), len(j2['htmlpopups'][0]['html'])))
