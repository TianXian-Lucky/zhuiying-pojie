import re, base64, json
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
cfg=json.load(open('logs/real_shell_resp.json',encoding='utf-8'))
# clear all popups and disable all kill flags
for k in ('popups','imagepopups','htmlpopups','inputpopups','Messagepopups','black_package_list','new_black_package_list','blackActivities'):
    cfg[k]=[]
cfg['enablePopups']=False; cfg['enableImagePopups']=False; cfg['enablehtmlPopups']=False
cfg['enableinputPopups']=False; cfg['enableMessagePopups']=False
cfg['black_package']=False
cfg['disable']=False
cfg['offline']=False
cfg['debug']=False
cfg['websocket']=False
cfg['enableHook']=False
cfg['keystate']='key正常'
for k in ('ban_Root','ban_Xposed','ban_Emulator','ban_VirtualApp','ban_DualApp'):
    cfg[k]=False
body=json.dumps(cfg,ensure_ascii=False,separators=(',',':')).encode('utf-8')
iv=bytes(range(16))
ct=AES.new(b'1234567890abcdef',AES.MODE_CBC,iv).encrypt(pad(body,16))
enc=base64.b64encode(iv+ct).decode()
xml=open('shell_config.xml',encoding='utf-8').read()
new_xml=re.sub(r'(<string name="config">).*?(</string>)', lambda m: m.group(1)+enc+m.group(2), xml, flags=re.S)
open('logs/shell_config_new.xml','w',encoding='utf-8',newline='').write(new_xml)
print({k:cfg[k] for k in ('disable','offline','debug','websocket','enableHook','enablehtmlPopups')})
