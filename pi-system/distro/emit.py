"""Send one ISO image through the output-only build port and retain its digest."""
import hashlib,sys,os,json,stat
from pathlib import Path
assert sys.argv[1:] in ([],['--probe'])
probe=bool(sys.argv[1:])
assert __debug__ and Path.cwd()==Path('/run/nu') and Path('/nu-builder').is_file()
channels=[p for d in ('virtio-ports','virtio_ports') for p in (Path('/sys/class')/d).glob('vport*/name') if p.read_text().strip()=='nu.iso']
assert len(channels)==1
node=Path('/dev')/channels[0].parent.name
assert node.resolve()==node and stat.S_ISCHR(node.stat().st_mode)
h=hashlib.sha256()
sent=0
with node.open('wb',buffering=0) as writer:
    while data:=sys.stdin.buffer.read(1024**2):
        if not sent and not probe:
            assert len(data)>65536 and data[510:512]==b'\x55\xaa'
            assert data[32769:32774]==b'CD001' and data[65537:65542]==b'CD001'
        h.update(data)
        sent+=len(data)
        assert sent<=6550*1024**2
        piece=memoryview(data)
        while piece:
            written=writer.write(piece)
            assert 0<written<=len(piece)
            piece=piece[written:]
        if sent%(512*1024**2)==0:print('Linux ISO bytes',sent,flush=True)
assert sent>1024**2 and sent%2048==0
result={'bytes':sent,'sha256':h.hexdigest()}
with Path('Written.json').open('x') as out:
    out.write(json.dumps(result,indent=2)+'\n')
print('NU-ISO-SENT',sent,result['sha256'],flush=True)
