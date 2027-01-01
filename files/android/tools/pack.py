# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a signed Android APK with only Android build-tools, a JDK and Python."""
from pathlib import Path
import os,subprocess,shutil,hashlib,zipfile,argparse,sys
HERE=Path(__file__).resolve().parents[1]
project_root=HERE.parents[1]
project=HERE.parent.name
if project not in ("files","create"):raise ValueError("Unexpected target")
release="nu_"+project.capitalize()+("_0.1.1" if project=="files" else "_0.1.0")
sys.path.insert(0,str(project_root/"shared/android"))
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
def build(base,qa,keys):
    sdk=Path(os.environ["ANDROID_HOME"]).resolve()
    bt=sdk/"build-tools/35.0.1"
    jdk=Path(os.environ["JAVA_HOME"])/"bin"
    win=os.name=="nt"
    exe=".exe" if win else ""
    plat=sdk/"platforms/android-35/android.jar"
    src=HERE/"qa" if qa else HERE
    name="nu_"+project.capitalize()+"_checks" if qa else release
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
    if qa:cp+=os.pathsep+str(base/"obj"/release/"classes.jar")
    sources=sorted((src/"src").rglob("*.java"))
    if not qa and project=="files":
        sources += [project_root/"mobile/src/art/nu/home/Nu.java",project_root/"mobile/src/art/nu/home/Machine.java"]
    sources += nu_resources.link(run,bt/("aapt2"+exe),plat,src,out,out/"base.apk",qa)
    run(jdk/("javac"+exe),"--release","8","-encoding","UTF-8","-g:none","-proc:none","-classpath",cp,"-d",classes,*sources)
    jar=out/"classes.jar"
    with zipfile.ZipFile(jar,"w") as z:
        for path in sorted(classes.rglob("*.class")):put(z,path,path.relative_to(classes).as_posix())
    d8=[java,"-Xmx1200m","-cp",bt/"lib/d8.jar","com.android.tools.r8.D8","--release","--min-api","28","--lib",plat,"--output",dex]
    if qa:d8+=["--classpath",base/"obj"/release/"classes.jar"]
    run(*d8,jar)
    unsigned=out/"unsigned.apk"
    shutil.copyfile(out/"base.apk",unsigned)
    with zipfile.ZipFile(unsigned,"a") as z:
        for path in sorted(dex.glob("*.dex")):put(z,path,path.name)
        if not qa:
            if project=="files":
                for path in sorted((project_root/"sdk/Files").iterdir()):
                    if path.is_file():put(z,path,"assets/"+path.name)
                put(z,project_root/"mobile/assets/tokens.txt","assets/tokens.txt")
                put(z,project_root/"sdk/examples/Read.nu","assets/Read.nu")
            elif project=="create":
                for path in sorted((project_root/"studio/Create").rglob("*")):
                    if path.is_file():put(z,path,"assets/app/"+path.relative_to(project_root/"studio/Create").as_posix())
                put(z,project_root/"typography/fonts/NuMono-Regular.ttf","assets/app/NuMono-Regular.ttf")
        elif (src/"vectors").is_dir():
            for path in sorted((src/"vectors").glob("*")):
                if path.is_file():put(z,path,"assets/"+path.name)
    align=bt/("zipalign"+exe)
    run(align,"-P","16","-f","4",unsigned,out/"aligned.apk")
    unsigned.unlink()
    app=target/(name+".apk")
    key=keys/"private"/"nu-home.p12"
    if not key.is_file() or not os.environ.get("NU_ANDROID_PASS"):raise ValueError("Provide the dedicated test key and NU_ANDROID_PASS")
    signer=[java,"-Xmx1500m","-jar",bt/"lib/apksigner.jar"]
    run(*signer,"sign","--ks",key,"--ks-type","PKCS12","--ks-key-alias","nu-home","--ks-pass","env:NU_ANDROID_PASS",
         "--v4-signing-enabled","false","--alignment-preserved","true","--out",app,out/"aligned.apk",env=dict(os.environ))
    run(*signer,"verify","--verbose","--print-certs",app)
    run(align,"-c","-P","16","4",app)
    run(bt/("aapt"+exe),"dump","permissions",app)
    with zipfile.ZipFile(app) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("Duplicate APK entry")
        if not qa and not any("nu_mono" in path for path in z.namelist()):raise ValueError("Missing font")
    (out/"aligned.apk").unlink()
    print("Signed",app.name,app.stat().st_size,digest(app))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("--keys",type=Path,required=True)
    p.add_argument("--qa",action="store_true")
    a=p.parse_args()
    build(a.work.resolve(),a.qa,a.keys.resolve())
