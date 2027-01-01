from pathlib import Path
import tarfile,os,lzma,io,sys,stat,struct,hashlib
def unpack(f,part='data'):
    with f.open('rb') as r:
        if r.read(8)!=b'!<arch>\n':raise ValueError('Debian ar')
        while hdr:=r.read(60):
            name=hdr[:16].decode('ascii').strip().rstrip('/')
            n=int(hdr[48:58].decode('ascii').strip())
            if name.startswith(part+'.tar.'):
                if n>300*1024**2:raise ValueError('Use streaming extraction')
                return tarfile.open(fileobj=io.BytesIO(r.read(n)),mode='r:*')
            r.seek(n+n%2,1)
    raise ValueError(f.name)
def save(p,b):
    if p.resolve()!=p:raise ValueError('Check path '+str(p))
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        if p.read_bytes()!=b:raise ValueError('Changed '+p.name)
    else:
        with p.open('xb') as f:f.write(b)
def linux_name(name):
    if name.startswith('./'):name=name[2:]
    if '..' in name.split('/') or '\\' in name or name.startswith('/') or '\0' in name:raise ValueError(name)
    return name
def pick(f,files):
    with unpack(f) as tar:
        return {linux_name(t.name):tar.extractfile(t).read() for t in tar if t.isfile() and linux_name(t.name) in files}
def modules(f):
    with unpack(f) as tar:
        return {linux_name(t.name):tar.extractfile(t).read() for t in tar if t.isfile() and (t.name.endswith(('.ko','.ko.xz','.ko.zst')) or t.name.startswith('./boot/'))}
if __name__=='__main__':
    import debian
    w=Path(os.environ['NU_PWORK'])
    items={r['Package']:r['Version'] for r in debian.paragraphs((w/'inputs/pi.status').open('rt',encoding='utf8',errors='replace')) if r['Status'].endswith(' installed')}
    print('Pi desktop presence',len(items))
    print(' '.join(k for k in sorted(items) if k.startswith(('python3-pyside','python3-pyqt','qt6-','libssl-dev','zlib1g-dev','gcc','firefox','thunar','raspi','pcmanfm','lxterminal','vlc','wireguard','meld','leafpad','mousepad','gnome-calculator','python3-pil','chromium','fonts-','xfce4','libqt6multimedia','python3-tk','python3-qrcode','python3-cryptography','python3-opencv','python3-numpy','network-manager','clamav','bwrap','bubblewrap','packag'))))
    for arch in ['arm64','amd64']:
        folder=w/'inputs/pool'
        f=next(folder.glob('linux-image-*_'+arch+'.deb'))
        names=modules(f)
        print(arch,'kernel',[k for k in names if k.startswith('boot/')],'modules',len(names))
        print(' '.join(Path(k).name for k in names if any(t in k for t in ('virtio','ext4','jbd2','mbcache','crc16','crc32c','squashfs','loop.','binfmt','sd_mod','ata_piix','libata','fat.','fat/','isofs','sr_mod','scsi_mod','libcrc','fuse.','overlay.','input/evdev','drm.','efi-frame'))))
        cfg=next(r for k,r in names.items() if k.startswith('boot/config-')).decode('utf8')
        print([i for i in cfg.splitlines() if i.startswith(('CONFIG_VIRTIO_BLK=','CONFIG_EXT4_FS=','CONFIG_VIRTIO_MMIO=','CONFIG_SQUASHFS=','CONFIG_VIRTIO_PCI=','CONFIG_DEVTMPFS=','CONFIG_TTY=','CONFIG_VT=','CONFIG_CRYPTO_CRC32C=','CONFIG_BINFMT_MISC='))])
        for k,r in names.items():
            if k.startswith(('boot/vmlinuz','boot/config')):save(w/'tools'/arch/Path(k).name,r)
        f=next(folder.glob('busybox-static*_'+arch+'.deb'))
        d=pick(f,['bin/busybox','usr/bin/busybox'])
        print('busybox',list(d))
        save(w/'tools'/arch/'busybox',next(iter(d.values())))
