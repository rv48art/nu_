"""Reproducible size comparison; executable bytecode is not a source archive."""
import gzip,zlib,lzma,json,pathlib,language5
from time import perf_counter

def measure():
 results=[]
 for name in ('demo.py','demo04.py','demo05.py'):
  source=pathlib.Path(__file__).with_name(name).read_bytes(); raw=language5.compile(source.decode()); start=perf_counter(); output=language5.run(raw)
  results.append(dict(file=name,source=len(source),gzip=len(gzip.compress(source,mtime=0)),zlib=len(zlib.compress(source,9)),xz=len(lzma.compress(source)),vm5=len(raw),output=output,execution_ms=round((perf_counter()-start)*1000,3)))
 return results
if __name__=='__main__': print(json.dumps(measure(),indent=2,ensure_ascii=False))
