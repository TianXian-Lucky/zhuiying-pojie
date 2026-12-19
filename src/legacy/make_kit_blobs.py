import json, base64, os, re
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

AES_KEY = b'1234567890abcdef'
cfg = json.load(open('logs/real_shell_resp.json', encoding='utf-8'))
clears = ('popups','imagepopups','htmlpopups','inputpopups','Messagepopups','black_package_list','new_black_package_list','blackActivities','kill_type','popup_keywords','popup_newkeywords','popup_type','replace','sp_put','sp_get','sp','dex_list','newactivity','view')
for k in clears:
    if isinstance(cfg.get(k), list):
        cfg[k] = []
for k in ('enablePopups','enableImagePopups','enablehtmlPopups','enableinputPopups','enableMessagePopups',
          'black_package','disable','offline','debug','websocket','enableHook','screen_priority',
          'enable_popup_kill_all','enable_popup_keywords','enable_sp_put','enable_sp_get','enable_sp','enabledex'):
    cfg[k] = False
cfg['keystate'] = 'key正常'
for k in ('ban_Root','ban_Xposed','ban_Emulator','ban_VirtualApp','ban_DualApp'):
    cfg[k] = False

def enc(obj):
    pt = json.dumps(obj, ensure_ascii=False, separators=(',',':')).encode('utf-8')
    iv = os.urandom(16)
    ct = AES.new(AES_KEY, AES.MODE_CBC, iv).encrypt(pad(pt,16))
    return base64.b64encode(iv+ct).decode('ascii')

nopopup = dict(cfg)
b1 = enc(nopopup)
open('logs/blob_nopopup.txt','w').write(b1)

card = dict(cfg)
html = open('fake_card.html', encoding='utf-8').read()
card['enablehtmlPopups'] = True
card['htmlpopups'] = [{'id':'32487','enable':True,'other':[],'lock':True,'white_list':[],'black_list':[],'html':html}]
b2 = enc(card)
open('logs/blob_card.txt','w').write(b2)

# verify roundtrip
def dec(b64):
    raw = base64.b64decode(b64); iv, ct = raw[:16], raw[16:]
    pt = AES.new(AES_KEY, AES.MODE_CBC, iv).decrypt(ct)
    padn = pt[-1]; pt = pt[:-padn]
    return json.loads(pt.decode('utf-8'))

j1 = dec(b1); j2 = dec(b2)
print('nopopup', len(b1), 'popups', len(j1['htmlpopups']), 'disable', j1['disable'], 'offline', j1['offline'])
print('card   ', len(b2), 'popups', len(j2['htmlpopups']), 'htmlLen', len(j2['htmlpopups'][0]['html']))
assert j1['disable'] is False and j1['offline'] is False and j1['htmlpopups'] == []
assert j2['htmlpopups'][0]['id'] == '32487'
print('OK')
