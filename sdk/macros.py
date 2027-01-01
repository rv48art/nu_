"""Versioned, closed, pure command extensions. Expand before native execution."""
import lexicon, hashlib, json
# Fixed identifiers, never reuse. Each expansion consumes its declared stack inputs.
COMMANDS={256:('square',1,1,[[3,4095],[2,4095],[2,4095],[6]]),257:('hypot',2,1,[[3,4095],[3,4094],[2,4094],[2,4094],[6],[2,4095],[2,4095],[6],[4],[25]]),258:('sum3',3,1,[[4],[4]]),259:('mean2',2,1,[[4],[1,'two'],[24]])}
# Scratch slots are reserved globally in this dialect.
def registry():
 return {'version':1,'commands':[{'id':i,'symbol':chr(0xe000+i),'name':v[0],'inputs':v[1],'outputs':v[2],'expansion':v[3]} for i,v in COMMANDS.items()]}
def digest():
 return hashlib.sha256(json.dumps(registry(),sort_keys=True,separators=(',',':')).encode()).hexdigest()
def assemble(spec):
 if not isinstance(spec,dict) or set(spec)!={'version','dictionary','constants','code'} or spec['version']!=1 or spec['dictionary']!=digest(): raise ValueError('dictionary mismatch')
 pool=spec['constants']; code=spec['code']
 if not isinstance(pool,list) or len(pool)>4096 or not isinstance(code,list) or not 1<=len(code)<=65536: raise ValueError('limits')
 pool=list(pool); rows=[]; offsets=[]; branches=[]
 for row in code:
  if not isinstance(row,list) or not 1<=len(row)<=2: raise ValueError('row')
  op=row[0]
  if isinstance(op,str) and len(op)==1 and 0xe000<=ord(op)<0xe200: op=ord(op)-0xe000
  if type(op)!=int: raise ValueError('symbol required')
  offsets.append(len(rows))
  if op in COMMANDS:
   if len(row)!=1: raise ValueError('macro arity')
   for r in COMMANDS[op][3]:
    r=list(r)
    if len(r)==2 and r[1]=='two':
     if not any(type(x)==int and x==2 for x in pool): pool.append(2)
     r[1]=next(i for i,x in enumerate(pool) if type(x)==int and x==2)
    rows.append(r)
  elif 0<=op<29:
   if op in (2,3) and (len(row)!=2 or type(row[1])!=int or row[1]>=4094): raise ValueError('reserved slot')
   if op in (12,13,14):
    if len(row)!=2 or type(row[1])!=int or not 0<=row[1]<len(code): raise ValueError('branch')
    branches.append((len(rows),row[1]))
   rows.append([op,*row[1:]])
  else: raise ValueError('unknown symbol')
  if len(rows)>65536: raise ValueError('expansion limit')
 for i,target in branches: rows[i][1]=offsets[target]
 return lexicon.assemble({'version':1,'constants':pool,'code':rows})
