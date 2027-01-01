"""HDD4 experimental bounded stack VM; no host calls."""
import ast, struct, operator, math
from compact import varint, readvar
OPS=['halt','const','load','store','add','sub','mul','div','mod','lt','eq','print','jump','jz','call','ret','array','index','len','pop','le','gt','ge','ne','true_div','sqrt','sin','cos','setindex']
ARG={1,2,3,12,13,14,16}
BIN={ast.Div:24,ast.Add:4,ast.Sub:5,ast.Mult:6,ast.FloorDiv:7,ast.Mod:8,ast.Lt:9,ast.Eq:10,ast.LtE:20,ast.Gt:21,ast.GtE:22,ast.NotEq:23}
def compile(src):
 if len(src)>65536: raise ValueError('source limit')
 tree=ast.parse(src); rows=[]; pool=[]; slots={}; funcs={}; calls=[]
 def emit(o,a=0): rows.append((o,a)); return len(rows)-1
 def patch(i,a): rows[i]=(rows[i][0],a)
 def slot(n):
  if n not in slots: slots[n]=len(slots)
  return slots[n]
 def const(v):
  if type(v) not in (int,str,float) or (type(v)==int and abs(v)>2**63-1) or (type(v)==str and len(v.encode())>4096): raise ValueError('constant')
  if type(v)==float and not math.isfinite(v): raise ValueError("nonfinite")
  for i,w in enumerate(pool):
   if type(w)==type(v) and w==v: break
  else: i=len(pool); pool.append(v)
  emit(1,i)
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
   if name in ('sqrt','sin','cos') and len(n.args)==1: expr(n.args[0]); emit({'sqrt':25,'sin':26,'cos':27}[name])
   elif name=='len' and len(n.args)==1: expr(n.args[0]); emit(18)
   elif name in funcs and len(n.args)==len(funcs[name][0]):
    for e in n.args: expr(e)
    calls.append((emit(14),name))
   else: raise ValueError('unsupported call')
  else: raise ValueError('unsupported expression')
 def stmts(body,infunc=False):
  for n in body:
   if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name): expr(n.value); emit(3,slot(n.targets[0].id))
   elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Subscript): expr(n.targets[0].value); expr(n.targets[0].slice); expr(n.value); emit(28)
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
 out=bytearray(b'VM5'+varint(len(pool)))
 for v in pool:
  if type(v)==int: out.extend(b'\0'+struct.pack('<q',v))
  elif type(v)==float: out.extend(b'\2'+struct.pack('<d',v))
  else:
   b=v.encode(); out.extend(b'\1'+varint(len(b))+b)
 for o,a in rows:
  out.append(o)
  if o in ARG: out.extend(varint(a))
 return bytes(out)
def run(data,limit=100000):
 return execute_prepared(prepare(data),limit)

def prepare(data):
 """Decode once. Only validated programs reach the executor."""
 if not data.startswith(b'VM5') or len(data)>1048576: raise ValueError('program header')
 count,p=readvar(data,3); pool=[]
 if count>4096: raise ValueError('pool limit')
 for _ in range(count):
  t=data[p]; p+=1
  if t==0:
   v=struct.unpack_from('<q',data,p)[0]; p+=8
   if v==-(2**63): raise ValueError("integer limit")
   pool.append(v)
  elif t==2:
   v=struct.unpack_from('<d',data,p)[0]; p+=8
   if not math.isfinite(v): raise ValueError('nonfinite')
   pool.append(v)
  elif t==1:
   n,p=readvar(data,p)
   if n>4096 or p+n>len(data): raise ValueError('string limit')
   pool.append(data[p:p+n].decode()); p+=n
  else: raise ValueError('constant type')
 rows=[]
 while p<len(data):
  if len(rows)>=100000: raise ValueError("instruction limit")
  o=data[p]; p+=1; a=0
  if o>=len(OPS) and o not in range(128,158): raise ValueError('opcode')
  if o in ARG: a,p=readvar(data,p)
  rows.append((o,a))
 for o,a in rows:
  if (o in (12,13,14) and a>=len(rows)) or (o==1 and a>=len(pool)) or (o in (2,3) and a>=4096) or (o==16 and a>4096): raise ValueError('operand')
 return tuple(pool),tuple(rows)

def execute_prepared(program,limit=100000,*,memory=None):
 """Execute a prepared program. Event callers supply private working memory."""
 pool,rows=program
 if not rows: raise ValueError('empty program')
 stack=[]; mem={} if memory is None else memory
 frames=[]; out=[]; pc=0; output_size=0; allocated=0
 ops={4:operator.add,5:operator.sub,6:operator.mul,7:operator.floordiv,8:operator.mod,9:operator.lt,10:operator.eq,20:operator.le,21:operator.gt,22:operator.ge,23:operator.ne,24:operator.truediv}
 pending=None
 fused={153:(146,128),154:(128,25),155:(130,146),156:(145,146),157:(141,146)}
 for _ in range(min(limit,1000000)):
  if pending is not None: o,a=pending,0; pending=None
  else:
   o,a=rows[pc]; pc+=1
   if o in fused: o,pending=fused[o]
  if o==0:
   if frames: raise ValueError('halt in function')
   if memory is not None and stack: raise ValueError('event left values on stack')
   return out
  if o==1: stack.append(pool[a])
  elif o==2:
   if memory is not None and a not in mem:raise ValueError(f'unset slot {a} at instruction {pc}')
   stack.append(mem[a])
  elif o==3: mem[a]=stack.pop()
  elif o in ops:
   y=stack.pop(); x=stack.pop()
   if type(x) in (int,float) and type(y) in (int,float):
    v=ops[o](x,y)
    if type(v)==bool: v=int(v)
   elif o==4 and type(x)==type(y)==str and len(x)+len(y)<=4096: v=x+y
   else: raise ValueError('operand type')
   if type(v)==int and abs(v)>2**63-1: raise ValueError('integer limit')
   if type(v)==float and not math.isfinite(v): raise ValueError('nonfinite')
   stack.append(v)
  elif o==11:
   v=stack.pop()
   if type(v) not in (int,str,float): raise ValueError('print scalar only')
   if len(out)>=4096:raise ValueError('output count limit')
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
   allocated+=a+1
   if memory is not None and allocated>262144: raise ValueError('event array limit')
   v=stack[-a:] if a else []
   if any(type(x) not in (int,str,float,list) for x in v): raise ValueError('array type')
   if a: del stack[-a:]
   stack.append(list(v))
  elif o==17:
   i=stack.pop(); v=stack.pop(); stack.append(v[i])
  elif o==18: stack.append(len(stack.pop()))
  elif o==19: stack.pop()
  elif o in (25,26,27):
   v={25:math.sqrt,26:math.sin,27:math.cos}[o](stack.pop())
   if not math.isfinite(v): raise ValueError('nonfinite')
   stack.append(v)
  elif o in range(128,137):
   k={128:1,129:2,130:3,131:2,132:1,133:2,134:2,135:3,136:4}[o]
   if len(stack)<k: raise ValueError('stack underflow')
   a=stack[-k:]; del stack[-k:]
   if any(type(v) not in (int,float) for v in a): raise ValueError('numeric operand')
   if o==128: v=a[0]*a[0]
   elif o==129: v=math.hypot(*a)
   elif o==130:
    t=a[1]+a[2]
    if type(t)==int and abs(t)>2**63-1: raise ValueError('integer limit')
    v=a[0]+t
   elif o==131: v=a[0]/2+a[1]/2
   elif o==132: v=abs(a[0])
   elif o==133: v=min(a)
   elif o==134: v=max(a)
   elif o==135:
    if a[1]>a[2]: raise ValueError("clamp bounds")
    v=min(max(a[0],a[1]),a[2])
   else: v=math.hypot(float(a[0])-float(a[2]),float(a[1])-float(a[3]))
   if (type(v)==int and abs(v)>2**63-1) or (type(v)==float and not math.isfinite(v)): raise ValueError('numeric limit')
   stack.append(v)
  elif o in (137,138,139,140):
   k={137:2,138:1,139:4,140:6}[o]
   if len(stack)<k: raise ValueError('stack underflow')
   a=stack[-k:]; del stack[-k:]
   if o==137:
    if any(type(x)!=str for x in a): raise ValueError('text operand')
    v=int(a[0]==a[1])
   else:
    if o==138:
     if type(a[0])!=list: raise ValueError('array operand')
     a=a[0]
    if any(type(x) not in (int,float) for x in a): raise ValueError('numeric operand')
    if o==138:
     v=0.0
     for x in a:
      v+=float(x)
      if not math.isfinite(v): raise ValueError('numeric limit')
    elif o==139: v=float(a[0])*float(a[2])+float(a[1])*float(a[3])
    else: v=math.hypot(math.hypot(float(a[0])-float(a[3]),float(a[1])-float(a[4])),float(a[2])-float(a[5]))
    if not math.isfinite(v): raise ValueError('numeric limit')
   stack.append(v)
  elif 141<=o<=147:
   k=6 if o==145 else 1
   if len(stack)<k: raise ValueError('stack underflow')
   a=stack[-k:]; del stack[-k:]
   if o<=144:
    a=a[0]
    if type(a)!=list or not a: raise ValueError('nonempty array required')
   if any(type(x) not in (int,float) for x in a): raise ValueError('numeric operand')
   a=list(map(float,a))
   if o in (141,144):
    m=sum(a)/len(a)
    v=m if o==141 else sum((x-m)*(x-m) for x in a)/len(a)
   elif o==142: v=min(a)
   elif o==143: v=max(a)
   elif o==145: v=a[0]*a[3]+a[1]*a[4]+a[2]*a[5]
   elif o==146: v=max(0.0,a[0])
   else:
    t=math.exp(-abs(a[0])); v=1/(1+t) if a[0]>=0 else t/(1+t)
   if not math.isfinite(v): raise ValueError('numeric limit')
   stack.append(v)
  elif 148<=o<=152:
   from matrixops import execute
   k=2 if o in (148,150) else 1
   if len(stack)<k: raise ValueError("stack underflow")
   args=stack[-k:]; del stack[-k:]
   stack.append(execute(o,*args))
  elif o==28:
   v=stack.pop(); i=stack.pop(); arr=stack.pop()
   if type(arr)!=list or type(i)!=int or type(v) not in (int,float,str): raise ValueError('scalar array assignment only')
   arr[i]=v
  if pc>=len(rows) and pending is None: raise ValueError("missing halt")
  if len(stack)>4096 or len(out)>4096 or len(mem)>4096: raise ValueError('resource limit')
 raise ValueError('instruction limit')
