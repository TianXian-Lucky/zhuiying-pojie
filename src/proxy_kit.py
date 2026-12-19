import base64, json, os, socket, threading, time, argparse
from urllib.parse import urlsplit
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

AES_KEY = b'1234567890abcdef'
LOG=None
def log(m):
    line='[%s] %s'%(time.strftime('%H:%M:%S'),m)
    print(line,flush=True)
    if LOG:
        open(LOG,'a',encoding='utf-8').write(line+'\n')

BASE = {
 "debug":False,"disable":False,"offline":False,"websocket":False,"enableHook":False,
 "ban_Root":False,"ban_Xposed":False,"ban_Emulator":False,"ban_VirtualApp":False,"ban_DualApp":False,
 "screen_priority":False,"blackActivities":[],"black_package":False,"black_package_list":[],"new_black_package_list":[],
 "enable_popup_kill_all":False,"kill_type":[],"enable_popup_keywords":False,"popup_keywords":[],"popup_newkeywords":[],
 "popup_type":[],"replace":[],"enable_sp_put":False,"sp_put":[],"enable_sp_get":False,"sp_get":[],"enable_sp":False,"sp":[],
 "enablePopups":False,"popups":[],"enableImagePopups":False,"imagepopups":[],
 "enablehtmlPopups":False,"htmlpopups":[],
 "enableMessagePopups":False,"Messagepopups":[],"enableinputPopups":False,"inputpopups":[],
 "enabledex":False,"dex_list":[],"newactivity":[],"view":[],
 "appid":62997,"appkey":"10961","keystate":"key正常",
}

def make_cfg(cardhtml):
    cfg=dict(BASE)
    if cardhtml:
        cfg["enablehtmlPopups"]=True
        cfg["htmlpopups"]=[{"id":"32487","enable":True,"other":[],"lock":True,"white_list":[],"black_list":[],"html":cardhtml}]
    return cfg

def aes_b64(cfg):
    pt=json.dumps(cfg,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    iv=os.urandom(16)
    ct=AES.new(AES_KEY,AES.MODE_CBC,iv).encrypt(pad(pt,16))
    return base64.b64encode(iv+ct)

def recv_req(conn):
    data=b''
    conn.settimeout(20)
    while b'\r\n\r\n' not in data:
        c=conn.recv(65536)
        if not c: break
        data+=c
    if b'\r\n\r\n' not in data: return None
    head,_,rest=data.partition(b'\r\n\r\n')
    lines=head.split(b'\r\n')
    rl=lines[0].decode('latin-1','replace')
    hdr={}
    for l in lines[1:]:
        if b':' in l:
            k,v=l.split(b':',1); hdr[k.strip().lower()]=v.strip()
    clen=int(hdr.get(b'content-length',b'0') or 0)
    body=rest
    while len(body)<clen:
        c=conn.recv(65536)
        if not c: break
        body+=c
    return rl,hdr,lines,body

def handle(conn,addr,cfg):
    try:
        r=recv_req(conn)
        if not r: conn.close(); return
        rl,hdr,lines,body=r
        parts=rl.split(' '); method=parts[0]; target=parts[1] if len(parts)>1 else ''
        if method=='CONNECT':
            host=target.split(':')[0].lower()
            if 'yunzhuru' in host:
                log('CONNECT %s -> 502'%target)
                conn.sendall(b'HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
                conn.close(); return
            # tunnel
            try:
                h,p=target.rsplit(':',1); up=socket.create_connection((h,int(p)),timeout=10)
                conn.sendall(b'HTTP/1.1 200 Connection established\r\n\r\n')
                def pipe(a,b):
                    try:
                        while True:
                            d=a.recv(65536)
                            if not d: break
                            b.sendall(d)
                    except Exception: pass
                    try: b.shutdown(socket.SHUT_WR)
                    except Exception: pass
                t1=threading.Thread(target=pipe,args=(conn,up),daemon=True); t1.start()
                t2=threading.Thread(target=pipe,args=(up,conn),daemon=True); t2.start()
                t1.join(); t2.join()
            except Exception as e:
                log('CONNECT %s tunnel err %s'%(target,e))
                try: conn.sendall(b'HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
                except Exception: pass
            finally:
                try: conn.close()
                except Exception: pass
            return
        if target.startswith('http://'):
            u=urlsplit(target); host=u.netloc; path=u.path+('?'+u.query if u.query else '')
        else:
            host=hdr.get(b'host',b'').decode('latin-1'); path=target
        hl=host.lower()
        if '/shell.php' in path:
            rb=aes_b64(cfg)
            log('shell.php %s -> %d B mode=%s'%(host,len(rb),'card' if cfg['htmlpopups'] else 'nopopup'))
            conn.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: '+str(len(rb)).encode()+b'\r\nConnection: close\r\n\r\n'+rb)
            conn.close(); return
        if '/kami/' in path:
            log('kami %s -> ok'%host)
            conn.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok')
            conn.close(); return
        if 'yunzhuru' in hl:
            log('unhandled yunzhuru %s %s -> 404'%(method,path[:100]))
            conn.sendall(b'HTTP/1.1 404 Not Found\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}')
            conn.close(); return
        # forward plain HTTP to real server
        try:
            h=host.split(':')[0]; port=int(host.split(':')[1]) if ':' in host else 80
            up=socket.create_connection((h,port),timeout=10)
            # rebuild request origin-form, connection close
            out=('%s %s HTTP/1.1\r\n'%(method,path)).encode()
            for l in lines[1:]:
                lk=l.split(b':',1)[0].strip().lower()
                if lk in (b'proxy-connection',b'connection',b'keep-alive'): continue
                out+=l+b'\r\n'
            out+=b'Connection: close\r\n\r\n'+body
            up.sendall(out)
            while True:
                d=up.recv(65536)
                if not d: break
                conn.sendall(d)
            up.close()
        except Exception as e:
            log('forward %s err %s'%(host,e))
            try: conn.sendall(b'HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
            except Exception: pass
        conn.close()
    except Exception as e:
        log('err %s'%e)
        try: conn.close()
        except Exception: pass

def main():
    global LOG
    ap=argparse.ArgumentParser()
    ap.add_argument('--port',type=int,default=8080)
    ap.add_argument('--mode',choices=['card','nopopup'],default='nopopup')
    ap.add_argument('--html',default='fake_card.html')
    ap.add_argument('--log',default='logs/proxy_kit.log')
    a=ap.parse_args()
    LOG=a.log
    html=None
    if a.mode=='card':
        html=open(a.html,encoding='utf-8').read()
    cfg=make_cfg(html)
    s=socket.socket(socket.AF_INET,socket.SOCK_STREAM); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    s.bind(('0.0.0.0',a.port)); s.listen(64)
    log('proxy_kit on %d mode=%s html=%s'%(a.port,a.mode,len(html) if html else 0))
    while True:
        c,ad=s.accept()
        threading.Thread(target=handle,args=(c,ad,cfg),daemon=True).start()

if __name__=='__main__':
    main()
