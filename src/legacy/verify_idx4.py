import zlib,tarfile,io
raw=open('logs/inject_backup_idx4.ab','rb').read()
idx=raw.find(b'none\n'); data=zlib.decompress(raw[idx+5:])
tf=tarfile.open(fileobj=io.BytesIO(data))
for m in tf.getmembers():
    print('==',m.name,m.size)
    if m.name.endswith('shell_protected.xml'):
        print(tf.extractfile(m).read().decode())
