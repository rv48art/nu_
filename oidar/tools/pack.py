# SPDX-License-Identifier: GPL-3.0-or-later
"""Compile the nu_ player and package the supplied RV48 starter library."""
from pathlib import Path
import json,argparse,hashlib,os,shutil,subprocess,sys,tempfile,zipfile
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"shared/android"))
import nu_resources
PHONE=ROOT/"oidar"
sys.path.insert(0,str(ROOT/"sdk"))
import nu_language as language

TITLES={"oidar":"Oidar"}
VERSION="0.1.2"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def run(*args,sign=False):
    environment=os.environ.copy()
    if not sign:environment.pop("NU_ANDROID_PASS",None)
    subprocess.run(list(map(str,args)),check=True,env=environment)
def write(z,name,data):
    if name in z.namelist():raise ValueError("Duplicate APK entry "+name)
    info=zipfile.ZipInfo(name,(2026,1,1,0,0,0));info.external_attr=0o100644<<16
    if isinstance(data,Path):
        info.file_size=data.stat().st_size
        with data.open("rb") as f,z.open(info,"w") as out:shutil.copyfileobj(f,out)
    else:z.writestr(info,data)
def assemble(app):
    folder=PHONE
    parts=sorted((folder/"nu").glob("*.nu"))
    if not parts:raise ValueError("Missing .nu scripts")
    source="".join(p.read_text("utf-8").rstrip()+"\n\n" for p in parts)
    symbols=language.notation(source)
    raw=language.compile_text(source)
    if not raw.startswith((b"VM6",b"VM5")) or raw!=language.compile_text(symbols):
        raise ValueError("Text and symbol app builds disagree")
    return {"main.nu":source.encode(),"main.nus":symbols.encode(),"main.nub":raw}
def compile_all(work,app):
    generated=work/"programs"/app
    generated.mkdir(parents=True,exist_ok=True)
    scripts=assemble(app)
    for name,value in scripts.items():(generated/name).write_bytes(value)
    print("Compiled",app,len(scripts["main.nu"].splitlines()),"source lines",len(scripts["main.nub"]),"VM bytes",sha(generated/"main.nub"),flush=True)
    return scripts
def build(work,app,scripts,signing,tests):
    sdk=Path(os.environ["ANDROID_HOME"]).resolve()
    bt=sdk/"build-tools/35.0.1"
    jdk=Path(os.environ["JAVA_HOME"])/"bin"
    exe=".exe" if os.name=="nt" else ""
    platform=sdk/"platforms/android-35/android.jar"
    src=PHONE/"android"

    mobile=ROOT/"mobile/src/art/nu/home"
    aapt=bt/("aapt2"+exe);zipalign=bt/("zipalign"+exe)
    java=jdk/("java"+exe)
    dest=work/"out";dest.mkdir(parents=True,exist_ok=True)
    if dest.resolve()!=dest:raise ValueError("Use a local build directory")
    with tempfile.TemporaryDirectory(prefix="oidar-",dir=work) as tmp:
        base=Path(tmp)
        if base.resolve().parent!=work:raise ValueError("Unexpected temporary path")
        for qa in ([False,True] if tests else [False]):
            name=TITLES[app]+"_"+("checks" if qa else VERSION)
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
                java_files.extend((mobile/"Nu.java",mobile/"Machine.java"))
            unsigned=build/"unsigned.apk"
            java_files += nu_resources.link(run,aapt,platform,folder,build,unsigned,qa)
            run(jdk/("javac"+exe),"-J-Xmx560m","--release","8","-proc:none","-encoding","UTF-8","-g:none","-classpath",cp,"-d",obj,*java_files)
            jar=build/"code.jar"
            with zipfile.ZipFile(jar,"w") as z:
                for p in sorted(obj.rglob("*.class")):write(z,p.relative_to(obj).as_posix(),p)
            d8=[java,"-Xmx768m","-cp",bt/"lib/d8.jar","com.android.tools.r8.D8","--thread-count","1","--release","--min-api","28","--lib",platform,"--output",dex]
            if qa:d8+=["--classpath",dep]
            run(*d8,jar)
            with zipfile.ZipFile(unsigned,"a") as z:
                for p in sorted(dex.glob("*.dex")):write(z,p.name,p)
                if not qa:
                    for key,data in scripts.items():write(z,"assets/"+key,data)
                    write(z,"assets/tokens.txt",ROOT/"mobile/assets/tokens.txt")
                    guide=ROOT/"studio/Assistant/catalogue.json"
                    if any(row.get("kind")!="podcast" for row in json.loads(guide.read_text("utf8"))):
                        raise ValueError("Radio and TV links must be added by the listener")
                    write(z,"assets/catalogue.json",guide)
                    owner=PHONE/"rv48"
                    manifest=owner/"SHA256SUMS"
                    if sha(manifest)!="e51efe992d6e4a92c51551b6b14ee629389e74d39ccc5a897a1262c15e7b3bf3":raise ValueError("Check RV48 release input manifest")
                    for line in manifest.read_text("utf8").splitlines():
                        check,rel=line.split("  ",1)
                        p=owner/rel
                        if p!=p.resolve() or not p.is_relative_to(owner) or sha(p)!=check or p.suffix not in ('.mp3','.webp','.json'):
                            raise ValueError("Check RV48 release material")
                        write(z,"assets/rv48/"+rel,p)
                else:
                    fixtures=PHONE/"tests/fixtures"
                    if not (fixtures/"Display.mp4").is_file():raise ValueError("Missing video test pattern")
                    for p in sorted(fixtures.glob("*")):
                        if not p.is_file() or p.suffix not in ('.xml','.mp3','.mp4','.m3u8','.ts','.json','.m3u','.pls'):raise ValueError("QA fixture")
                        write(z,"assets/fixtures/"+p.name,p)
            aligned=build/"aligned.apk"
            run(zipalign,"-f","4",unsigned,aligned)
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
            run(zipalign,"-c","4",apk)
            run(bt/("aapt"+exe),"dump","permissions",apk)
            with zipfile.ZipFile(apk) as z:
                if z.testzip() or len(set(z.namelist()))!=len(z.namelist()):raise ValueError("Invalid archive")
                if not qa and z.read("assets/main.nub")!=scripts["main.nub"]:raise ValueError("Mismatched nu_ app")
            print("Signed" if signing is not None else "Unsigned",apk.name,apk.stat().st_size,sha(apk),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("--target",choices=tuple(TITLES)+("all",),default="all")
    p.add_argument("--keys",type=Path)
    p.add_argument("--qa",action="store_true")
    p.add_argument("--programs-only",action="store_true")
    args=p.parse_args()
    work=args.work.absolute()
    work.mkdir(parents=True,exist_ok=True)
    if work.resolve()!=work or work.is_relative_to(PHONE):raise ValueError("Use a separate local work directory")
    for target in (TITLES if args.target=="all" else (args.target,)):
        scripts=compile_all(work,target)
        if not args.programs_only:build(work,target,scripts,args.keys,args.qa)
