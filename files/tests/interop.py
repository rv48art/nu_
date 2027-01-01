from pathlib import Path
import tempfile,sys,random,subprocess
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'sdk'))
import nu_file as n
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    (p/'java').mkdir()
    r=random.Random(222)
    for i,ext in enumerate(n.EXT):
        src=p/("Coast "+str(i)+" 東京."+ext)
        src.write_bytes((b"\0"*n.CHUNK+r.randbytes(n.CHUNK)+("nu_ "+ext).encode()) if i%7==0 else r.randbytes(i*11))
        n.pack(src,p)
    subprocess.run(["javac","--release","8","-encoding","UTF-8","-d",str(p),
                    str(root/"files/android/src/art/nu/files/Container.java"),str(root/"files/tests/Interop.java")],check=True)
    subprocess.run(["java","-cp",str(p),"art.nu.files.Interop",str(n.TABLE/"types.tsv"),str(p)],check=True)
    count=0
    for encoded in (p/'java').iterdir():
        info=n.restore(encoded,p/'java',allow_program=True)
        assert (p/info.original).read_bytes()==(p/'java'/info.original).read_bytes()
        count+=1
    assert count==len(n.EXT)
    print("PASS Python ·",count,"cross-runtime round trips")
