"""Create small offline test inputs. Uses user-provided artwork and synthetic test noise."""
from pathlib import Path
import os,sys,subprocess,shutil,wave,random
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'sdk'))
import nu_file as codec
dest=root/'files/android/qa/vectors'
dest.mkdir(exist_ok=True,parents=True)
raw=Path(sys.argv[1]).resolve()
raw.mkdir(exist_ok=True,parents=True)
from imageio_ffmpeg import get_ffmpeg_exe
def transcode(*args):
    subprocess.run([get_ffmpeg_exe(),'-nostdin','-loglevel','error','-y',*map(str,args)],check=True)
for path in dest.glob("*"):
    if path.name in ("Paradise.nuimg","Scope.nuaud","Motion.nuvid","Square.nuapp","Note.nufile"):
        path.unlink()
shutil.copyfile(next((root/'studio/Games').rglob("paradise_emblem_light_1024.png")),raw/'Paradise.png')
(raw/'Square.nu').write_bytes(b"# nu_ sample\npush 12\npush 12\nmul\nprint\nhalt\n")
(raw/'Note.txt').write_bytes(("nu_ Files\nLocal media and programs.\n"*4000).encode())
with wave.open(str(raw/'Scope.wav'),"wb") as w:
    w.setparams((1,2,44100,0,"NONE","not compressed"))
    rng=random.Random(23)
    w.writeframes(b"".join(int(rng.randint(-400,400)).to_bytes(2,'little',signed=True) for i in range(44100)))
transcode('-i',raw/'Scope.wav','-codec:a','libmp3lame','-b:a','96k',raw/'Scope.mp3')
transcode('-f','lavfi','-i','testsrc2=s=320x180:r=15:d=1','-i',raw/'Scope.wav','-c:v','libx264','-preset','veryfast','-threads','2','-pix_fmt','yuv420p','-b:v','175k','-c:a','aac','-b:a','64k','-movflags','+faststart',raw/'Motion.mov')
for name in ['Paradise.png','Scope.mp3','Motion.mov','Square.nu','Note.txt']:
    info=codec.pack(raw/name,dest)
    print(info.filename,info.size,info.sha256)
