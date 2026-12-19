import io, tarfile, zlib

pkg = 'com.example.lieying'
cert_der = open('logs/cert_orig.der','rb').read()
sig_hex = cert_der.hex().upper()
assert len(sig_hex) == 1676, len(sig_hex)

manifest = '\n'.join(['1', pkg, '60', '29', '', '0', '1', sig_hex]) + '\n'

cfg_xml = open('logs/shell_config_new.xml', encoding='utf-8').read()

# shell_protected.xml: start URL index at 4 = http://*.yunzhuru.com/shell.php
sp_protected = "<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n    <int name=\"last_url_index\" value=\"4\" />\n    <string name=\"last_url_source\">post</string>\n</map>\n"

tar_buf = io.BytesIO()
tf = tarfile.open(fileobj=tar_buf, mode='w', format=tarfile.USTAR_FORMAT)
def add(name, data, mode=0o600):
    ti = tarfile.TarInfo(name)
    ti.size = len(data); ti.mode = mode; ti.mtime = 0
    ti.uid = 0; ti.gid = 0; ti.uname = ''; ti.gname = ''
    ti.type = tarfile.REGTYPE
    tf.addfile(ti, io.BytesIO(data))

add(f'apps/{pkg}/_manifest', manifest.encode('ascii'))
add(f'apps/{pkg}/sp/shell_config.xml', cfg_xml.encode('utf-8'))
add(f'apps/{pkg}/sp/shell_protected.xml', sp_protected.encode('utf-8'))
tf.close()
tar_data = tar_buf.getvalue()

header = b'ANDROID BACKUP\n5\n1\nnone\n'
ab = header + zlib.compress(tar_data)
open('logs/inject_backup_idx4.ab','wb').write(ab)
print('manifest', len(manifest), 'cfg', len(cfg_xml), 'sp', len(sp_protected), 'tar', len(tar_data), 'ab', len(ab))
