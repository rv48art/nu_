# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a signed Android APK with only Android build-tools, a JDK and Python."""
from pathlib import Path
import os,subprocess,shutil,hashlib,zipfile,argparse,sys
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE.parent/"shared/android"))
import nu_resources
sys.path.insert(0,str(HERE/"tools"))
from speech import speech
sys.path.insert(0,str(HERE.parent/"sdk"))
import nu_language as language
MODEL="Qwen3-0.6B-Q8_0.gguf"
HASH="9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031"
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
    name="nu_Home_checks" if qa else "nu_Home_0.4.4"+("_light" if small else "")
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
    if qa:cp+=os.pathsep+str(base/"obj/nu_Home_0.4.4"/"classes.jar")
    sources=sorted((src/"src").rglob("*.java"))
    if not qa:
        sources.extend([HERE/"tests"/"NuTest.java",HERE.parent/"shared/android/art/nu/policy/Rules.java"])
    sources += nu_resources.link(run,bt/("aapt2"+exe),plat,src,out,out/"base.apk",qa)
    run(jdk/("javac"+exe),"--release","8","-encoding","UTF-8","-g:none","-proc:none","-classpath",cp,"-d",classes,*sources)
    jar=out/"classes.jar"
    with zipfile.ZipFile(jar,"w") as z:
        for path in sorted(classes.rglob("*.class")):put(z,path,path.relative_to(classes).as_posix())
    d8=[java,"-Xmx1200m","-cp",bt/"lib/d8.jar","com.android.tools.r8.D8","--thread-count","1","--release","--min-api","28","--lib",plat,"--output",dex]
    if qa:d8+=["--classpath",base/"obj/nu_Home_0.4.4/classes.jar"]
    run(*d8,jar)
    unsigned=out/"unsigned.apk"
    shutil.copyfile(out/"base.apk",unsigned)
    with zipfile.ZipFile(unsigned,"a") as z:
        for path in sorted(dex.glob("*.dex")):put(z,path,path.name)
        if qa:
            # Optional, locally generated synthetic WAVs are confined to the separate test APK.
            for path in sorted((base/"synthetic").glob("phrase_*.wav")):
                if path.stat().st_size>500000:raise ValueError("Oversized speech test")
                put(z,path,"assets/spoken/"+path.name)
        if not qa:
            for path in sorted((HERE/"assets").glob("*")):
                if path.is_file():put(z,path,"assets/"+path.name)
            put(z,HERE/"tests/reference.tsv","assets/reference.tsv")
            put(z,HERE.parent/"shared/policies/Rank.nu","assets/policies/Rank.nu")
            put(z,HERE.parent/"shared/policies/Excerpt.nu","assets/policies/Excerpt.nu")
            put(z,HERE.parent/"shared/policies/WebScope.nu","assets/policies/WebScope.nu")
            for program in ("Route","Digest","Answer","Phrasebook","Spoken","Pages","auku_","Write","Translate","Mind","Personal","Learn","News","Peers","Routines"):
                path=HERE.parent/"shared/auku"/(program+".nu")
                put(z,path,"assets/auku/"+program+".nu")
                source=path.read_text("utf-8")
                glyphs=language.notation(source)
                payload=language.compile_text(source)
                if payload!=language.compile_text(glyphs):raise ValueError("auku_ symbol mismatch")
                for ext,data in [(".nus",glyphs.encode()),(".nub",payload)]:
                    item=zipfile.ZipInfo("assets/auku/"+program+ext,(2026,1,1,0,0,0))
                    item.external_attr=0o100644<<16
                    z.writestr(item,data)
            for abi in abis:
                native=out/abi/"libauku.so"
                native.parent.mkdir()
                run(tools/("llvm-strip"+exe),"--strip-unneeded",base/abi/"libauku.so","-o",native)
                put(z,native,"lib/"+abi+"/libauku.so")
            speech(z,base/"vendor/speech",tools,abis,out,put,run)
            if not small:
                model=base/"vendor"/MODEL
                if digest(model)!=HASH:raise ValueError("Unexpected offline model")
                put(z,model,"assets/auku.gguf")
    align=bt/("zipalign"+exe)
    run(align,"-P","16","-f","4",unsigned,out/"aligned.apk")
    unsigned.unlink()
    # Never overwrite a hard-linked delivery or an earlier build on a failed sign.
    app=out/"signed.apk"
    key=(keys or base)/"private"/"nu-home.p12"
    if not key.is_file() or not os.environ.get("NU_ANDROID_PASS"):raise ValueError("Provide the dedicated test key and NU_ANDROID_PASS")
    signer=[java,"-Xmx1500m","-jar",bt/"lib/apksigner.jar"]
    run(*signer,"sign","--ks",key,"--ks-type","PKCS12","--ks-key-alias","nu-home","--ks-pass","env:NU_ANDROID_PASS",
         "--v4-signing-enabled","false","--out",app,out/"aligned.apk",env=dict(os.environ))
    run(*signer,"verify","--verbose","--print-certs",app)
    run(align,"-c","-P","16","4",app)
    run(bt/("aapt"+exe),"dump","permissions",app)
    with zipfile.ZipFile(app) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        assert not z.testzip()
    (out/"aligned.apk").unlink()
    os.replace(app,target/(name+".apk"))
    app=target/(name+".apk")
    print("Signed",app.name,app.stat().st_size,digest(app))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("--keys",type=Path,help="Local signing root. Defaults to work.")
    p.add_argument("--qa",action="store_true")
    p.add_argument("--light",action="store_true",help="Development only. Requires previously initialized weights.")
    p.add_argument("--abi",choices=("arm64-v8a","x86_64"),action="append")
    a=p.parse_args()
    build(a.work.resolve(),a.qa,a.light,a.abi or ["arm64-v8a","x86_64"],a.keys)
