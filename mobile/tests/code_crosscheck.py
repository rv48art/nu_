# SPDX-License-Identifier: GPL-3.0-or-later
"""Run only the built-in CodeTest fixtures, never a document or model reply."""
from pathlib import Path
import subprocess,sys,math,shutil,re,os
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/"sdk"))
import nu_language as lang
def equal(a,b):
    if a==b:return True
    try:return math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-9)
    except ValueError:return False
def check(wanted,answer,case):
    a=wanted.splitlines();b=answer.splitlines()
    if len(a)!=len(b) or any(not equal(x,y) for x,y in zip(a,b)):raise AssertionError((case,a,b))
def run(folder):
    node=shutil.which("node")
    if not node:raise RuntimeError("Node is required for JavaScript fixtures")
    count=int((folder/"count.txt").read_text())
    checked=0
    for i in range(1,count+1):
        wanted=(folder/f"{i}.nums").read_text("utf-8")
        for ext in ["nu","nus"]:
            code=lang.compile_text((folder/f"{i}.{ext}").read_text("utf-8"))
            result=lang.execute(code)
            output="".join(f"{o}\n" for o in result)
            check(wanted,output,(i,ext));checked+=1
        for ext in ["py","js","original.py","original.js"]:
            path=folder/f"{i}.{ext}"
            if not path.exists():continue
            args=[node,"--no-warnings","--max-old-space-size=96"] if ext.endswith("js") else [sys.executable,"-ISB","-X","utf8"]
            p=subprocess.run([*args,str(path)],capture_output=True,encoding="utf-8",timeout=8,stdin=subprocess.DEVNULL,
                env={k:os.environ[k] for k in ("PATH","SYSTEMROOT","TEMP","TMP","WINDIR","LANG","LC_ALL") if k in os.environ})
            if p.returncode:raise AssertionError((path,p.stderr[:600]))
            check(wanted,p.stdout,(i,ext));checked+=1
    print(f"PASS   {count} coding fixtures, {checked} independent executions on nu_ SDK, Python and Node")
if __name__=="__main__":run(Path(sys.argv[1]).resolve())
