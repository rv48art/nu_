"""Version 1 command symbols: direct assembly to existing VM5/6. No host calls."""
import argparse, json, pathlib, struct, math, getpass
import language5, constants
from compact import varint
NAMES=tuple(language5.OPS)
ALIASES={'core':{},'python':{'print()':'print','return':'ret','+':'add','-':'sub','*':'mul','//':'div','/':'true_div','len()':'len'},'javascript':{'console.log()':'print','return':'ret','+':'add','-':'sub','*':'mul'},'c':{'return':'ret','+':'add','-':'sub','*':'mul'}}
# PUA glyphs map to the original 8-dot font. Only opcode bytes are symbols.
def registry():
 return {'version':1,'commands':[{'id':i,'name':n,'symbol':chr(0xe000+i),'xy':[i%16,i//16],'xyz':[i%256,0,0],'operand':('constant_index' if i==1 else 'instruction_index' if i in (12,13,14) else 'slot' if i in (2,3) else 'count' if i==16 else None)} for i,n in enumerate(NAMES)],'aliases':ALIASES,'semantics':'Haru VM semantics; aliases are mnemonic conveniences, not full language translation'}
def assemble(spec):
 if not isinstance(spec,dict) or set(spec)-{'version','dialect','constants','code'} or spec.get('version')!=1: raise ValueError('schema/version')
 dialect=spec.get('dialect','core'); aliases=ALIASES[dialect]; pool=spec['constants']; code=spec['code']
 if not isinstance(pool,list) or len(pool)>4096 or not isinstance(code,list) or not 1<=len(code)<=65536: raise ValueError('limits')
 out=bytearray(b'VM5'+varint(len(pool)))
 for v in pool:
  if type(v)==int and -2**63<=v<2**63: out.extend(b'\0'+struct.pack('<q',v))
  elif type(v)==float and math.isfinite(v): out.extend(b'\2'+struct.pack('<d',v))
  elif type(v)==str and len(v.encode())<=4096:
   b=v.encode();out.extend(b'\1'+varint(len(b))+b)
  else: raise ValueError('constant')
 for row in code:
  if not isinstance(row,list) or not 1<=len(row)<=2: raise ValueError('instruction')
  s=row[0]
  if type(s)==int: op=s
  elif isinstance(s,str): op=ord(s)-0xe000 if len(s)==1 and 0xe000<=ord(s)<0xe100 else NAMES.index(aliases.get(s,s))
  else: raise ValueError('symbol')
  if not 0<=op<len(NAMES) or len(row)!=1+int(op in language5.ARG): raise ValueError('opcode/arity')
  out.append(op)
  if op in language5.ARG:
   a=row[1]; bound=len(pool) if op==1 else len(code) if op in (12,13,14) else 4097
   if type(a)!=int or not 0<=a<bound: raise ValueError('operand')
   out.extend(varint(a))
 if len(out)>1048576: raise ValueError('bytecode limit')
 return constants.pack(bytes(out))
def main():
 import secure
 p=argparse.ArgumentParser();p.add_argument('action',choices=['registry','assemble']);p.add_argument('source',nargs='?');p.add_argument('destination',nargs='?');p.add_argument('--secure',action='store_true');p.add_argument('--poly',action='store_true');a=p.parse_args()
 if a.action=='registry': print(json.dumps(registry(),ensure_ascii=False,indent=2));return
 if not a.source or not a.destination:p.error('source and destination required')
 with open(a.source,'rb') as f: raw=f.read(2097153)
 if len(raw)>2097152:raise ValueError('input limit')
 blob=secure.pack(assemble(json.loads(raw)),1,getpass.getpass('Password: ') if a.secure or a.poly else None,a.poly)
 with open(a.destination,'xb') as f:f.write(blob)
if __name__=='__main__':main()
