from pathlib import Path
import tempfile,sys,hashlib,wave,subprocess
from imageio_ffmpeg import get_ffmpeg_exe
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'sdk'))
import nu_file as codec,nu_language
d=Path(sys.argv[1])
vectors=root/'files/android/qa/vectors'
for p in d.glob('Android-*'):
    info=codec.verify(p)
    assert info==codec.verify(vectors/p.name[8:]) or info.sha256==codec.verify(vectors/p.name[8:]).sha256
    print("PASS",info.original,info.sha256[:16])
assert len(list(d.glob('Android-*')))==5
for name in ['Scope.wav','Motion.wav']:
    with wave.open(str(d/name)) as w:
        assert w.getnchannels()==1 and w.getsampwidth()==2 and w.getframerate()==44100 and w.getnframes()>40000
        assert any(w.readframes(44100))
        print("PASS PCM",name,w.getnframes(),"frames")
for name in ['Paradise.jpg','Paradise.webp','Motion.mp4']:
    cmd=[get_ffmpeg_exe(),'-nostdin','-v','error','-xerror','-i',str(d/name),'-map','0:v:0']
    if name.endswith('.mp4'):cmd+=['-map','0:a:0']
    subprocess.run(cmd+['-f','null','-'],check=True)
    print("PASS decoded",name)
nub=(d/'Square.nub').read_bytes()
assert nu_language.execute(nub)==[144]
print("PASS Android VM build to Windows",nu_language.execute(nub))
