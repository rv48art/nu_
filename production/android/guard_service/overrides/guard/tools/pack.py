# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a signed Android APK with only Android build-tools, a JDK and Python."""
from pathlib import Path
import os,subprocess,shutil,hashlib,zipfile,argparse,sys
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE.parent/"shared/android"))
import nu_resources
def digest(file):
    with open(file,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def run(*a,env=None):
    child=dict(os.environ) if env is None else env
    if env is None:child.pop("NU_ANDROID_PASS",None)
    subprocess.run(list(map(str,a)),check=True,env=child)
def put(z,path,name):
    info=zipfile.ZipInfo(name,(2026,1,1,0,0,0))
    info.external_attr=0o100644<<16
    info.file_size=path.stat().st_size
    with path.open("rb") as f,z.open(info,"w") as out:shutil.copyfileobj(f,out,1024*1024)
def build(base,qa,small,abis,keys):
    sdk=Path(os.environ["ANDROID_HOME"]).resolve()
    bt=sdk/"build-tools/35.0.1"
    jdk=Path(os.environ["JAVA_HOME"])/"bin"
    win=os.name=="nt"
    exe=".exe" if win else ""
    tools=sdk/"ndk/28.1.13356709/toolchains/llvm/prebuilt"/("windows-x86_64" if win else "linux-x86_64")/"bin"
    plat=sdk/"platforms/android-35/android.jar"
    src=HERE/"qa" if qa else HERE
    name="nu_Guard_checks" if qa else "nu_Guard_0.3.12"+("_light" if small else "")
    target=base/"out"
    target.mkdir(exist_ok=True,parents=True)
    out=base/"obj"/name
    if out.exists():
        if out.is_symlink() or out.resolve()!=out:raise ValueError("Unexpected output directory")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    classes=out/"classes"
    classes.mkdir()
    dex=out/"dex"
    dex.mkdir()
    java=jdk/("java"+exe)
    cp=str(plat)
    if qa:cp+=os.pathsep+str(base/"obj/nu_Guard_0.3.12"/"classes.jar")
    sources=sorted((src/"src").rglob("*.java"))
    shared=HERE.parent/"shared"
    if not qa:
        home=HERE.parent/"mobile"/"src/art/nu/home"
        sources += [home/"Nu.java",HERE/"runtime/Machine.java",shared/"android/art/nu/policy/Rules.java",shared/"android/art/nu/policy/Vpn.java"]
    sources += nu_resources.link(run,bt/("aapt2"+exe),plat,src,out,out/"base.apk",qa)
    run(jdk/("javac"+exe),"--release","8","-encoding","UTF-8","-g:none","-proc:none","-classpath",cp,"-d",classes,*sources)
    jar=out/"classes.jar"
    with zipfile.ZipFile(jar,"w") as z:
        for path in sorted(classes.rglob("*.class")):put(z,path,path.relative_to(classes).as_posix())
    d8=[java,"-Xmx512m","-cp",bt/"lib/d8.jar","com.android.tools.r8.D8","--release","--min-api","28","--lib",plat,"--output",dex]
    if qa:d8+=["--classpath",base/"obj/nu_Guard_0.3.12/classes.jar"]
    run(*d8,jar)
    unsigned=out/"unsigned.apk"
    shutil.copyfile(out/"base.apk",unsigned)
    with zipfile.ZipFile(unsigned,"a") as z:
        for path in sorted(dex.glob("*.dex")):put(z,path,path.name)
        if not qa:
            for path in sorted((HERE/"assets").glob("*")):
                if path.is_file():put(z,path,"assets/"+path.name)
            put(z,HERE.parent/"mobile/assets/tokens.txt","assets/tokens.txt")
            for rule in ("Engine","Excerpt","PackageScope","FileIntegrity","FactoryName","Release","Database","ScanPower","NextCheck","Protection","WebScope","Vpn"):
                put(z,shared/"policies"/(rule+".nu"),"assets/policies/"+rule+".nu")
            payload=base/"payload"
            for abi in abis:
                for file in sorted((payload/"native"/abi).glob("*")):
                    if file.name.startswith("libnu_"):put(z,file,"lib/"+abi+"/"+file.name)
                    elif file.name in ('libclamav.so','libclammspack.so','libfreshclam.so'):put(z,file,"assets/engine/"+abi+"/"+file.name)
                    else:put(z,file,"assets/runtime/"+abi+"/"+file.name)
            put(z,payload/"termux-autobuilds.gpg","assets/termux-autobuilds.gpg")
            put(z,payload/"ca.pem","assets/ca.pem")
            put(z,payload/"clamav.crt","assets/clamav.crt")
            for file in sorted((payload/"notices").rglob("*")):
                if file.is_file():put(z,file,"assets/"+file.relative_to(payload).as_posix())
            if not small:
                lock=__import__("json").loads((HERE/"tools/native.lock.json").read_text("utf-8"))
                for database in ("main.cvd","daily.cvd","bytecode.cvd"):
                    if digest(payload/database)!=lock[database]:raise ValueError("Unexpected signature database")
                    put(z,payload/database,"assets/"+database)
    align=bt/("zipalign"+exe)
    run(align,"-P","16","-f","16384",unsigned,out/"aligned.apk")
    unsigned.unlink()
    app=target/(name+".apk")
    key=keys/"private"/"nu-home.p12"
    if not key.is_file() or not os.environ.get("NU_ANDROID_PASS"):raise ValueError("Provide the dedicated test key and NU_ANDROID_PASS")
    signer=[java,"-Xmx512m","-jar",bt/"lib/apksigner.jar"]
    run(*signer,"sign","--ks",key,"--ks-type","PKCS12","--ks-key-alias","nu-home","--ks-pass","env:NU_ANDROID_PASS",
         "--v4-signing-enabled","false","--alignment-preserved","true","--out",app,out/"aligned.apk",env=dict(os.environ))
    run(*signer,"verify","--verbose","--print-certs",app)
    run(align,"-c","-P","16","4",app)
    run(bt/("aapt"+exe),"dump","permissions",app)
    with zipfile.ZipFile(app) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        with app.open("rb") as f:
            for info in z.infolist():
                if info.filename.startswith(("assets/runtime/","assets/engine/","lib/")):
                    import struct
                    f.seek(info.header_offset+26)
                    start=info.header_offset+30+sum(struct.unpack("<HH",f.read(4)))
                    if start%16384 or info.compress_type!=0:raise ValueError("Native alignment")
        assert not z.testzip()
    (out/"aligned.apk").unlink()
    print("Signed",app.name,app.stat().st_size,digest(app))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("--keys",type=Path,required=True)
    p.add_argument("--qa",action="store_true")
    p.add_argument("--light",action="store_true",help="Development only. Requires previously provisioned databases.")
    p.add_argument("--abi",choices=("arm64-v8a","x86_64"),action="append")
    a=p.parse_args()
    build(a.work.resolve(),a.qa,a.light,a.abi or ["arm64-v8a","x86_64"],a.keys.resolve())
