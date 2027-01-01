# SPDX-License-Identifier: GPL-3.0-or-later
"""Create a reproducible nu_ Portal APK from verified boot assets and engine builds."""
from pathlib import Path
import argparse,hashlib,os,shutil,subprocess,sys,tempfile,zipfile
ROOT=Path(__file__).resolve().parents[2]
PHONE=ROOT/"portal"
VERSION="0.2.3"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def run(*args,sign=False):
    environment=os.environ.copy()
    if not sign:environment.pop("NU_ANDROID_PASS",None)
    subprocess.run(list(map(str,args)),check=True,env=environment)
def write(z,name,data,compressed=False):
    if name in z.namelist():raise ValueError("Duplicate APK entry "+name)
    info=zipfile.ZipInfo(name,(2026,1,1,0,0,0));info.external_attr=0o100644<<16
    if compressed:info.compress_type=zipfile.ZIP_DEFLATED
    if isinstance(data,Path):
        info.file_size=data.stat().st_size
        with data.open("rb") as f,z.open(info,"w") as out:shutil.copyfileobj(f,out)
    else:z.writestr(info,data)

def verified(work):
    folder=work/"rom"
    lock={}
    for line in (folder/'SHA256SUMS').read_text('ascii').splitlines():
        digest,name=line.split('  ')
        if name in lock or name not in ("Image","fw_jump.bin","system.squashfs","home.ext4","kernel.config"):raise ValueError("Unexpected boot asset")
        f=folder/name
        if f.resolve()!=f or digest!=sha(f):raise ValueError("Incorrect boot input "+name)
        lock[name]=(digest,f.stat().st_size)
    if len(lock)!=5 or lock["home.ext4"][1]!=96<<20:raise ValueError("Invalid data disk")
    with (folder/"Image").open("rb") as f:b=f.read(64)
    if b[56:60]!=b'RSC\x05' and b[48:53]!=b'RISCV':raise ValueError("Not a RISC-V Linux Image")
    if not 0<int.from_bytes(b[16:24],'little')<32<<20:raise ValueError("Image too large for FW_JUMP")
    with (folder/"system.squashfs").open("rb") as f:
        if f.read(4)!=b"hsqs":raise ValueError("Missing compressed read-only Linux drive")
    return lock

def config(lock,source):
    out=["// Generated only from the verified release inputs.",
         "package art.nu.portal;","final class Images {"]
    for key,name in (("LINUX","Image"),("SBI","fw_jump.bin"),("ROM","system.squashfs"),("STORE","home.ext4")):
        digest,size=lock[name]
        out.append(' static final String '+key+'="'+digest+'";')
        out.append(' static final long '+key+'_BYTES='+str(size)+'L;')
    out.append("}")
    source.write_text("\n".join(out)+"\n","utf8")

def build(work,lock,signing,tests):
    sdk=Path(os.environ["ANDROID_HOME"]).resolve()
    bt=sdk/"build-tools/35.0.1"
    jdk=Path(os.environ["JAVA_HOME"])/"bin"
    exe=".exe" if os.name=="nt" else ""
    platform=sdk/"platforms/android-35/android.jar"
    src=PHONE/"android"

    aapt=bt/("aapt2"+exe);zipalign=bt/("zipalign"+exe)
    java=jdk/("java"+exe)
    dest=work/"out";dest.mkdir(parents=True,exist_ok=True)
    if dest.resolve()!=dest:raise ValueError("Use a local build directory")
    with tempfile.TemporaryDirectory(prefix="portal-",dir=work) as tmp:
        base=Path(tmp)
        if base.resolve().parent!=work:raise ValueError("Unexpected temporary path")
        for qa in ([False,True] if tests else [False]):
            name="nu_Portal"+"_"+("checks" if qa else VERSION)
            folder=src/"qa" if qa else src
            build=base/("test" if qa else "app")
            obj=build/"classes";obj.mkdir(parents=True)
            dex=build/"dex";dex.mkdir()
            cp=str(platform);dep=base/"app/code.jar"
            if qa:
                java_files=sorted((src/"qa").rglob("*.java"))
                cp+=os.pathsep+str(dep)
            else:
                java_files=sorted((src/"src").rglob("*.java"))
                config(lock,build/"Images.java")
                java_files.append(build/"Images.java")
                java_files.extend(ROOT/name for name in (
                    "mobile/src/art/nu/home/Nu.java", "guard/runtime/Machine.java",
                    "shared/android/art/nu/policy/Rules.java","shared/android/art/nu/policy/Vpn.java"))
            run(jdk/("javac"+exe),"-J-Xmx560m","--release","8","-proc:none","-encoding","UTF-8","-g:none","-classpath",cp,"-d",obj,*java_files)
            jar=build/"code.jar"
            with zipfile.ZipFile(jar,"w") as z:
                for p in sorted(obj.rglob("*.class")):write(z,p.relative_to(obj).as_posix(),p)
            d8=[java,"-Xmx768m","-cp",bt/"lib/d8.jar","com.android.tools.r8.D8","--thread-count","1","--release","--min-api","29","--lib",platform,"--output",dex]
            if qa:d8+=["--classpath",dep]
            run(*d8,jar)
            unsigned=build/"unsigned.apk"
            link=[aapt,"link","--manifest",folder/"AndroidManifest.xml","-I",platform,"-o",unsigned]
            if not qa:
                run(aapt,"compile","--dir",src/"res","-o",build/"res.zip")
                link.append(build/"res.zip")
            run(*link)
            with zipfile.ZipFile(unsigned,"a") as z:
                for p in sorted(dex.glob("*.dex")):write(z,p.name,p)
                if not qa:
                    for key in ("fw_jump.bin","Image","system.squashfs","home.ext4"):
                        write(z,"assets/guest/"+key,work/"rom"/key,True)
                    write(z,"assets/policies/Vpn.nu",ROOT/"shared/policies/Vpn.nu")
                    write(z,"assets/tokens.txt",ROOT/"mobile/assets/tokens.txt")
                    for item in ("NuRound-Regular.ttf","NuRound-SemiBold.ttf","NuRound-Bold.ttf","NuMono-Regular.ttf","OFL.txt"):
                        write(z,"assets/fonts/"+item,ROOT/"typography"/"fonts"/item)
                    for abi in ("arm64-v8a","x86_64"):
                        lib=work/("portal-"+abi)/"libnuportal.so"
                        if lib.resolve()!=lib or not lib.is_file():raise ValueError("Build the native engines first")
                        write(z,"lib/"+abi+"/"+lib.name,lib)
            aligned=build/"aligned.apk"
            run(zipalign,"-P","16","-f","4",unsigned,aligned)
            if signing is None:
                apk=dest/(name+"-unsigned.apk")
                shutil.copyfile(aligned,apk)
            else:
                key=signing/"private/nu-home.p12"
                if not key.is_file() or not os.environ.get("NU_ANDROID_PASS"):raise ValueError("Use the local signing helper.")
                signer=[java,"-Xmx560m","-jar",bt/"lib/apksigner.jar"]
                apk=dest/(name+".apk")
                signed=build/"signed.apk"
                run(*signer,"sign","--ks",key,"--ks-type","PKCS12","--ks-key-alias","nu-home","--ks-pass","env:NU_ANDROID_PASS",
                    "--v4-signing-enabled","false","--out",signed,aligned,sign=True)
                run(*signer,"verify","--verbose","--print-certs",signed)
                os.replace(signed,apk)
            run(zipalign,"-c","-P","16","4",apk)
            run(bt/("aapt"+exe),"dump","permissions",apk)
            with zipfile.ZipFile(apk) as z:
                if z.testzip() or len(set(z.namelist()))!=len(z.namelist()):raise ValueError("Invalid archive")
                if not qa:
                    for key in ("fw_jump.bin","Image","system.squashfs","home.ext4"):
                        with z.open("assets/guest/"+key) as f:
                            if hashlib.file_digest(f,"sha256").hexdigest()!=lock[key][0]:raise ValueError("Boot image mismatch")
            print("Signed" if signing is not None else "Unsigned",apk.name,apk.stat().st_size,sha(apk),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("--keys",type=Path)
    p.add_argument("--qa",action="store_true")
    args=p.parse_args()
    work=args.work.absolute()
    if work.resolve()!=work or work.is_relative_to(PHONE):raise ValueError("Use a separate local build directory")
    build(work,verified(work),args.keys,args.qa)
