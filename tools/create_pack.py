"""Generate the portable creator tables from the actual nu_ SDK and rules."""
from pathlib import Path
import json
import sys
import shutil
import hashlib
import base64

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/"sdk"))
import nu_language as nu
import nu_file

def bundle():
    here=BASE/"studio/Create"
    font="const NU_FACE=\"data:font/ttf;base64,"+base64.b64encode((BASE/"typography/fonts/NuMono-Regular.ttf").read_bytes()).decode("ascii")+"\";\n"
    if not (here/"face.js").exists() or (here/"face.js").read_bytes()!=font.encode("ascii"):
        (here/"face.js").write_bytes(font.encode("ascii"))
    out=here/"programs.js"
    rules={}
    for path in sorted((here/"Rules").glob("*.nu")):
        data=path.read_text("utf8")
        nu.compile_text(data)
        rules[path.stem]=data
    table={"tokens":nu.TOKENS,"names":nu.BY_ID,"rules":rules,
           "types":nu_file.EXT,"suffix":nu_file.SUFFIX,"files":list(nu_file.FAMILY)}
    payload="/* Generated from the nu_ SDK. Edit Rules/*.nu and run tools/create_pack.py. */\nconst PACK="+json.dumps(table,ensure_ascii=True,sort_keys=True,separators=(',',':'))+";\n"
    if out.exists() and out.read_bytes()==payload.encode("utf8"):return
    out.write_bytes(payload.encode("utf8"))
    print("Updated",out.name,len(rules),"nu_ programs and",len(table["tokens"]),"names and symbols.")

if __name__=="__main__":bundle()
