#!/usr/bin/env python3
"""decfake.py — 本地「菜鸟云验证」替身服务器

用途:
    在手机上把 app 的验证请求劫持到本机，返回一个「已授权」的配置。
    绕过的是**服务端判定**（disable / keystate），而不是改 APK ——
    APK 原封不动，签名不变，壳的自检全部通过。

协议（从 s0.java 与 i.java 完整还原，均已实测）:

    请求:
      POST /shell.php?version=166&appid=62997
      Content-Type: application/x-www-form-urlencoded
      body: package=...&version_name=...&version_code=...&appid=62997
            &appkey=10961&key=<卡密>&did=<设备ID>&system_dns_ip=
            &shell_version=166&brand=...&model=...&android_version=...
            &sdk_int=...&abi=...

    响应:
      Base64( IV[16] + AES-CBC-PKCS5(json) )
      密钥 = "1234567890abcdef"

运行:
    python tools/decfake.py --port 8443
      # 生成自签证书 fake.pem / fake.key（首次运行自动生成）

手机端劫持（root）:
    # 1) 让 yunzhuru.cn 解析到本机
    adb shell su -c "echo '10.0.2.2 shell.yunzhuru.cn shell.yunzhuru.com yunzhuru.cn yunzhuru.com' >> /system/etc/hosts"
    # 或更稳: 用 iptables 把 443 转到本机代理

    # 2) 起服务
    python tools/decfake.py --port 8443

    # 3) app 里随便输卡密 -> 立即放行
"""
import argparse
import base64
import json
import os
import socket
import ssl
import sys
import threading

AES_KEY = b'1234567890abcdef'
HTML_PATH = None   # 由 --html 设置

# 一份「已授权」的配置：把所有会触发自杀/拦截的开关全部关掉
AUTHORIZED = {
    "debug": False,
    "disable": False,          # ← 关键：不 disable
    "offline": False,
    "websocket": False,
    "enableHook": False,
    "ban_Root": False,
    "ban_Xposed": False,
    "ban_Emulator": False,
    "ban_VirtualApp": False,
    "ban_DualApp": False,
    "screen_priority": False,
    "blackActivities": [],
    "black_package": False,
    "black_package_list": [],
    "new_black_package_list": [],
    "enable_popup_kill_all": False,
    "kill_type": [],
    "enable_popup_keywords": False,
    "popup_keywords": [],
    "popup_newkeywords": [],
    "popup_type": [],
    "replace": [],
    "enable_sp_put": False,
    "sp_put": [],
    "enable_sp_get": False,
    "sp_get": [],
    "enable_sp": False,
    "sp": [],
    "enablePopups": False,
    "popups": [],
    "enableImagePopups": False,
    "imagepopups": [],
    "enablehtmlPopups": False,
    "htmlpopups": [],  # 由 --html 传入时填充
    "enableMessagePopups": False,
    "Messagepopups": [],
    "enableinputPopups": False,
    "inputpopups": [],
    "enabledex": False,
    "dex_list": [],
    "newactivity": [],
    "view": [],
    "appid": 62997,
    "appkey": "10961",
    "keystate": "key正常",      # ← 关键
}


def aes_encrypt_json(obj):
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import pad
    import os as _os
    pt = json.dumps(obj, ensure_ascii=False).encode('utf-8')
    iv = _os.urandom(16)
    c = AES.new(AES_KEY, AES.MODE_CBC, iv)
    ct = c.encrypt(pad(pt, 16))
    return base64.b64encode(iv + ct).decode('ascii')


def make_cert(cert_path, key_path):
    """生成自签证书"""
    if os.path.exists(cert_path) and os.path.exists(key_path):
        return
    try:
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        import datetime

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COMMON_NAME, u'yunzhuru.cn'),
        ])
        cert = (x509.CertificateBuilder()
                .subject_name(subject)
                .issuer_name(issuer)
                .public_key(key.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(datetime.datetime.utcnow() - datetime.timedelta(days=1))
                .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=3650))
                .add_extension(x509.SubjectAlternativeName([
                    x509.DNSName(u'yunzhuru.cn'),
                    x509.DNSName(u'yunzhuru.com'),
                    x509.DNSName(u'shell.yunzhuru.cn'),
                    x509.DNSName(u'shell.yunzhuru.com'),
                    x509.DNSName(u'abc.yunzhuru.com'),
                    x509.DNSName(u'abc.yunzhuru.cn'),
                ]), critical=False)
                .sign(key, hashes.SHA256()))
        open(cert_path, 'wb').write(cert.public_bytes(serialization.Encoding.PEM))
        open(key_path, 'wb').write(key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()))
        print('[cert] generated %s / %s' % (cert_path, key_path))
    except ImportError:
        print('[cert] cryptography 未安装，请 pip install cryptography')
        sys.exit(1)


class Handler(threading.Thread):
    def __init__(self, conn, addr, mode):
        super().__init__(daemon=True)
        self.conn = conn
        self.addr = addr
        self.mode = mode

    def run(self):
        try:
            data = b''
            self.conn.settimeout(10)
            while b'\r\n\r\n' not in data:
                chunk = self.conn.recv(65536)
                if not chunk:
                    break
                data += chunk
            head, _, rest = data.partition(b'\r\n\r\n')
            lines = head.split(b'\r\n')
            reqline = lines[0].decode('latin-1', 'replace')
            headers = {}
            for l in lines[1:]:
                if b':' in l:
                    k, v = l.split(b':', 1)
                    headers[k.strip().lower()] = v.strip()
            clen = int(headers.get(b'content-length', b'0') or 0)
            body = rest
            while len(body) < clen:
                chunk = self.conn.recv(65536)
                if not chunk:
                    break
                body += chunk

            print('\n[req] %s  from %s' % (reqline, self.addr[0]))
            try:
                print('  body: %s' % body.decode('utf-8', 'replace')[:400])
            except Exception:
                pass

            # 卡密验证端点：/kami/ 走明文 ok
            if '/kami/' in reqline:
                print('  -> /kami/ VERIFY -> 200 "ok"')
                rb = b'ok'
                resp = (b'HTTP/1.1 200 OK\r\n'
                        b'Content-Type: text/plain; charset=utf-8\r\n'
                        b'x-kami-nonce: deadbeefdeadbeef\r\n'
                        b'x-kami-sign-time: 1797246002\r\n'
                        b'x-kami-sign-token: 00000000000000000000000000000000\r\n'
                        b'Content-Length: ' + str(len(rb)).encode() + b'\r\n'
                        b'Connection: close\r\n\r\n' + rb)
                self.conn.sendall(resp)
                return

            if self.mode == 'authorized':
                payload = aes_encrypt_json(AUTHORIZED)
            else:
                payload = aes_encrypt_json({"disable": True, "keystate": "key不合法"})

            resp_body = payload.encode('ascii')
            resp = (b'HTTP/1.1 200 OK\r\n'
                    b'Content-Type: application/json\r\n'
                    b'Content-Length: ' + str(len(resp_body)).encode() + b'\r\n'
                    b'Connection: close\r\n\r\n' + resp_body)
            self.conn.sendall(resp)
            print('  -> 200, %d B (mode=%s)' % (len(resp_body), self.mode))
        except Exception as e:
            print('  [err] %s' % e)
        finally:
            try:
                self.conn.close()
            except Exception:
                pass


def serve(port, mode, cert, key):
    # 若传了 --html，把篡改后的卡密页 HTML 塞进 htmlpopups
    if HTML_PATH and os.path.exists(HTML_PATH):
        html = open(HTML_PATH, encoding='utf-8').read()
        AUTHORIZED['enablehtmlPopups'] = True
        AUTHORIZED['htmlpopups'] = [{
            'id': '32487',
            'enable': True,
            'other': [],
            'lock': True,
            'white_list': [],
            'black_list': [],
            'html': html,
        }]
        print('[html] loaded %s (%d B) into htmlpopups[0]' % (HTML_PATH, len(html)))

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    # 兼容旧 TLS（app 强制 1.2/1.3，这里放宽）
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(('0.0.0.0', port))
    s.listen(16)
    print('[serve] https://0.0.0.0:%d  mode=%s' % (port, mode))
    print('[serve] 手机端: adb reverse tcp:%d tcp:%d' % (port, port))
    while True:
        conn, addr = s.accept()
        try:
            tls = ctx.wrap_socket(conn, server_side=True)
        except Exception as e:
            print('[tls] handshake fail from %s: %s' % (addr[0], e))
            try:
                conn.close()
            except Exception:
                pass
            continue
        Handler(tls, addr, mode).start()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8443)
    ap.add_argument('--mode', choices=['authorized', 'denied'], default='authorized')
    ap.add_argument('--cert', default='fake.pem')
    ap.add_argument('--key', default='fake.key')
    ap.add_argument('--html', default=None,
                    help='篡改后的卡密页 HTML（tools/make_fake_html.py 生成）')
    args = ap.parse_args()
    global HTML_PATH
    HTML_PATH = args.html
    make_cert(args.cert, args.key)
    serve(args.port, args.mode, args.cert, args.key)


if __name__ == '__main__':
    main()

