import argparse, ast, struct, zlib, operator
from pathlib import Path
MAGIC=b'HDD1'; OPS={'const':1,'load':2,'store':3,'add':4,'sub':5,'mul':6,'div':7,'print':8,'halt':9,'lt':10,'jump':11,'jz':12,'eq':13,'mod':14}
def pack(data,kind):
 c=zlib.compress(data,9); return MAGIC+bytes([kind,len(c)<len(data)])+(c if len(c)<len(data) else data)
def unpack(data):
 if data[:4]!=MAGIC or len(data)<6 or data[4] not in (0,1) or data[5] not in (0,1): raise ValueError('Invalid HDD file')
 return data[4],zlib.decompress(data[6:]) if data[5] else data[6:]
def compile_source(src):
 out=bytearray(); names={}
 def emit(op,arg=None):
  out.append(OPS[op]); p=len(out)
  if arg is not None: out.extend(struct.pack('<i',arg))
  return p
 def patch(p): struct.pack_into('<i',out,p,len(out))
 def slot(n): return names.setdefault(n,len(names))
 def expr(n):
  if isinstance(n,ast.Constant) and type(n.value) is int: emit('const',n.value)
  elif isinstance(n,ast.Name): emit('load',slot(n.id))
  elif isinstance(n,ast.BinOp) and type(n.op) in bins: expr(n.left);expr(n.right);emit(bins[type(n.op)])
  elif isinstance(n,ast.Compare) and len(n.ops)==1 and type(n.ops[0]) in comps: expr(n.left);expr(n.comparators[0]);emit(comps[type(n.ops[0])])
  else: raise ValueError('Unsupported expression: '+ast.dump(n))
 def stmt(n):
  if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name): expr(n.value);emit('store',slot(n.targets[0].id))
  elif isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='print' and len(n.value.args)==1 and not n.value.keywords: expr(n.value.args[0]);emit('print')
  elif isinstance(n,ast.While) and not n.orelse:
   start=len(out);expr(n.test);p=emit('jz',0)
   for s in n.body: stmt(s)
   emit('jump',start);patch(p)
  elif isinstance(n,ast.If):
   expr(n.test);p=emit('jz',0)
   for s in n.body: stmt(s)
   q=emit('jump',0);patch(p)
   for s in n.orelse: stmt(s)
   patch(q)
  else: raise ValueError('Unsupported statement: '+ast.dump(n))
 bins={ast.Add:'add',ast.Sub:'sub',ast.Mult:'mul',ast.FloorDiv:'div',ast.Mod:'mod'};comps={ast.Lt:'lt',ast.Eq:'eq'}
 for n in ast.parse(src).body: stmt(n)
 emit('halt');return bytes(out)
def run(code,limit=1000000):
 stack=[]; mem={}; pc=0; output=[]; binary={4:operator.add,5:operator.sub,6:operator.mul,7:operator.floordiv,10:operator.lt,13:operator.eq,14:operator.mod}
 for _ in range(limit):
  if not 0<=pc<len(code): raise ValueError('Invalid program counter')
  op=code[pc];pc+=1
  if op in (1,2,3,11,12): arg=struct.unpack_from('<i',code,pc)[0];pc+=4
  if op==1: stack.append(arg)
  elif op==2: stack.append(mem[arg])
  elif op==3: mem[arg]=stack.pop()
  elif op in binary: b=stack.pop();a=stack.pop();stack.append(binary[op](a,b))
  elif op==8: output.append(stack.pop())
  elif op==9: return output
  elif op==11: pc=arg
  elif op==12:
   if not stack.pop(): pc=arg
  else: raise ValueError('Unknown opcode')
 raise RuntimeError('Instruction limit exceeded')
def main():
 p=argparse.ArgumentParser();p.add_argument('action',choices=['encode','decode','compile','run','glyphs']);p.add_argument('source');p.add_argument('destination',nargs='?');a=p.parse_args();data=Path(a.source).read_bytes()
 if a.action=='run':
  kind,code=unpack(data)
  if kind!=1: raise ValueError('Not executable')
  for x in run(code): print(x)
  return
 if not a.destination: p.error('destination required')
 if a.action=='encode': result=pack(data,0)
 elif a.action=='decode':
  kind,result=unpack(data)
  if kind!=0: raise ValueError('Executable does not preserve source')
 elif a.action=='compile': result=pack(compile_source(data.decode('utf-8')),1)
 else: result=''.join(chr(0xe000+b) for b in data).encode('utf-8')
 Path(a.destination).write_bytes(result)
if __name__=='__main__': main()
