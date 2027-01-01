"""Offline checks for the embedded codec, shared language rules and header examples."""
from pathlib import Path
import tempfile,hashlib,sys,json,base64,re
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from build import build,nu,nu_file
import nu_read
def main():
 page=build()
 assert b"connect-src 'none'" in page and b"script-src 'sha256-" in page
 for el in ['script','style']:
  raw=re.search('<'+el+'>(.*?)</'+el+'>',page.decode('utf-8'),re.S)[1]
  assert base64.b64encode(hashlib.sha256(raw.encode()).digest()) in page
 print('Quick Read',hashlib.sha256(page).hexdigest())
 program=nu.compile_text((here/'Header.nu').read_text('utf8'))
 rules=json.loads((here/'prefixes.json').read_text('utf8'))
 n=0
 with tempfile.TemporaryDirectory() as folder:
  for tag,label,start in rules+[['unknown','Unrecognised prefix',[97]],['empty','Empty file',[]]]:
   raw=Path(folder)/(tag+'.bin')
   value=bytes([0 if x is None else x for x in start])
   if tag not in ('nu','empty'):value+=b'x'*515
   if tag=='nu':
    assert nu.Session(program).event(1,1,5,'bin',8,'',raw.name,8,'',*value)==[label]
    continue
   raw.write_bytes(value)
   dst=raw.with_suffix('.nufile')
   nu_file.pack(raw,dst)
   for p in (raw,dst):
    assert [v for v in nu_read.read(program,p,'bytes') if v]==[[label]],label
    n+=1
 print('PASS',len(rules),'header patterns, unknown and empty. Input checks',n)
if __name__=='__main__':main()
