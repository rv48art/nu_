"""HDD4 experimental bounded stack VM; no host calls."""
import ast, struct, operator
from compact import varint, readvar
OPS=['halt','const','load','store','add','sub','mul','div','mod','lt','eq','print','jump','jz','call','ret','array','index','len','pop','le','gt','ge','ne']
ARG={1,2,3,12,13,14,16}
BIN={ast.Add:4,ast.Sub:5,ast.Mult:6,ast.FloorDiv:7,ast.Mod:8,ast.Lt:9,ast.Eq:10,ast.LtE:20,ast.Gt:21,ast.GtE:22,ast.NotEq:23}
def compile(src):
 if len(src)>65536: raise ValueError('source limit')
 tree=ast.parse(src); rows=[]; pool=[]; slots={}; funcs={}; calls=[]
 def emit(o,a=0): rows.append((o,a)); return len(rows)-1
 def patch(i,a): rows[i]=(rows[i][0],a)
 def slot(n):
  if n not in slots: slots[n]=len(slots)
  return slots[n]
 def const(v):
  if type(v) not in (int,str) or (type(v)==int and abs(v)>2**63-1) or (type(v)==str and len(v.encode())>4096): raise ValueError('constant')
  if v not in pool: pool.append(v)
  emit(1,pool.index(v))
 def expr(n):
  if isinstance(n,ast.Constant): const(n.value)
  elif isinstance(n,ast.Name): emit(2,slot(n.id))
  elif isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub): const(0); expr(n.operand); emit(5)
  elif isinstance(n,ast.BinOp): expr(n.left); expr(n.right); emit(BIN[type(n.op)])
  elif isinstance(n,ast.Compare) and len(n.ops)==1: expr(n.left); expr(n.comparators[0]); emit(BIN[type(n.ops[0])])
  elif isinstance(n,ast.List):
   for e in n.elts: expr(e)
   emit(16,len(n.elts))
  elif isinstance(n,ast.Subscript): expr(n.value); expr(n.slice); emit(17)
  elif isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and not n.keywords:
   name=n.func.id
   if name=='len' and len(n.args)==1: expr(n.args[0]); emit(18)
   elif name in funcs and len(n.args)==len(funcs[name][0]):
    for e in n.args: expr(e)
    calls.append((emit(14),name))
   else: raise ValueError('unsupported call')
  else: raise ValueError('unsupported expression')
 def stmts(body,infunc=False):
  for n in body:
   if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name): expr(n.value); emit(3,slot(n.targets[0].id))
   elif isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='print' and len(n.value.args)==1 and not n.value.keywords: expr(n.value.args[0]); emit(11)
   elif isinstance(n,ast.Return) and infunc and n.value is not None: expr(n.value); emit(15)
   elif isinstance(n,ast.If):
    expr(n.test); j=emit(13); stmts(n.body,infunc); k=emit(12); patch(j,len(rows)); stmts(n.orelse,infunc); patch(k,len(rows))
   elif isinstance(n,ast.While) and not n.orelse:
    start=len(rows); expr(n.test); j=emit(13); stmts(n.body,infunc); emit(12,start); patch(j,len(rows))
   else: raise ValueError('unsupported statement')
 for n in tree.body:
  if isinstance(n,ast.FunctionDef):
   a=n.args
   if n.name in funcs or n.name in ('len','print') or n.decorator_list or a.defaults or a.kwonlyargs or a.posonlyargs or a.vararg or a.kwarg: raise ValueError('unsupported function')
   funcs[n.name]=([x.arg for x in a.args],n.body)
 stmts([n for n in tree.body if not isinstance(n,ast.FunctionDef)]); emit(0)
 addresses={}
 for name,(args,body) in funcs.items():
  addresses[name]=len(rows)
  for a in reversed(args): emit(3,slot(a))
  stmts(body,True); const(0); emit(15)
 for i,name in calls: patch(i,addresses[name])
 out=bytearray(b'VM4'+varint(len(pool)))
 for v in pool:
  if type(v)==int: out.extend(b'\0'+struct.pack('<q',v))
  else:
   b=v.encode(); out.extend(b'\1'+varint(len(b))+b)
 for o,a in rows:
  out.append(o)
  if o in ARG: out.extend(varint(a))
 return bytes(out)
def run(data,limit=100000):
 if not data.startswith(b'VM4') or len(data)>1048576: raise ValueError('program header')
 count,p=readvar(data,3); pool=[]
 if count>4096: raise ValueError('pool limit')
 for _ in range(count):
  t=data[p]; p+=1
  if t==0: pool.append(struct.unpack_from('<q',data,p)[0]); p+=8
  elif t==1:
   n,p=readvar(data,p)
   if n>4096 or p+n>len(data): raise ValueError('string limit')
   pool.append(data[p:p+n].decode()); p+=n
  else: raise ValueError('constant type')
 rows=[]
 while p<len(data):
  o=data[p]; p+=1; a=0
  if o>=len(OPS): raise ValueError('opcode')
  if o in ARG: a,p=readvar(data,p)
  rows.append((o,a))
 for o,a in rows:
  if (o in (12,13,14) and a>=len(rows)) or (o==1 and a>=len(pool)) or (o in (2,3,16) and a>4096): raise ValueError('operand')
 stack=[]; mem={}; frames=[]; out=[]; pc=0; output_size=0
 ops={4:operator.add,5:operator.sub,6:operator.mul,7:operator.floordiv,8:operator.mod,9:operator.lt,10:operator.eq,20:operator.le,21:operator.gt,22:operator.ge,23:operator.ne}
 for _ in range(min(limit,1000000)):
  o,a=rows[pc]; pc+=1
  if o==0:
   if frames: raise ValueError('halt in function')
   return out
  if o==1: stack.append(pool[a])
  elif o==2: stack.append(mem[a])
  elif o==3: mem[a]=stack.pop()
  elif o in ops:
   y=stack.pop(); x=stack.pop()
   if type(x)==type(y)==int: v=int(ops[o](x,y))
   elif o==4 and type(x)==type(y)==str and len(x)+len(y)<=4096: v=x+y
   else: raise ValueError('operand type')
   if type(v)==int and abs(v)>2**63-1: raise ValueError('integer limit')
   stack.append(v)
  elif o==11:
   v=stack.pop()
   if type(v) not in (int,str): raise ValueError('print scalar only')
   output_size+=len(str(v).encode())
   if output_size>65536: raise ValueError('output limit')
   out.append(v)
  elif o==12: pc=a
  elif o==13:
   if not stack.pop(): pc=a
  elif o==14:
   if len(frames)>=32: raise ValueError('call depth')
   frames.append((pc,mem)); mem={}; pc=a
  elif o==15: pc,mem=frames.pop()
  elif o==16:
   if a>len(stack): raise ValueError('stack underflow')
   v=stack[-a:] if a else []
   if any(type(x) not in (int,str) for x in v): raise ValueError('nested arrays unsupported')
   if a: del stack[-a:]
   stack.append(tuple(v))
  elif o==17:
   i=stack.pop(); v=stack.pop(); stack.append(v[i])
  elif o==18: stack.append(len(stack.pop()))
  elif o==19: stack.pop()
  if len(stack)>4096 or len(out)>4096 or len(mem)>4096: raise ValueError('resource limit')
 raise ValueError('instruction limit')
