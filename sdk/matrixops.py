"""Bounded binary64 vector and matrix operations."""
import math

def vector(v):
 if type(v)!=list or not 1<=len(v)<=256 or any(type(x) not in (int,float) or not math.isfinite(x) for x in v): raise ValueError('invalid vector')
 return list(map(float,v))
def matrix(v):
 if type(v)!=list or not 1<=len(v)<=64: raise ValueError('invalid matrix')
 a=[vector(r) for r in v]
 if len(a[0])>64 or any(len(r)!=len(a[0]) for r in a): raise ValueError('matrix shape')
 return a
def execute(o,a,b=None):
 if o in (148,149,152):
  a=vector(a)
  if o!=152 and len(a)!=3: raise ValueError('expected 3-vector')
  if o==148:
   b=vector(b)
   if len(b)!=3: raise ValueError('expected 3-vector')
   r=[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
  elif o==149:
   scale=max(map(abs,a))
   if not scale: raise ValueError('zero vector')
   a=[x/scale for x in a]; n=math.sqrt(sum(x*x for x in a)); r=[x/n for x in a]
  else:
   m=max(a); a=[math.exp(x-m) for x in a]; n=sum(a); r=[x/n for x in a]
  return vector(r)
 a=matrix(a)
 if o==151:return [list(r) for r in zip(*a)]
 b=matrix(b)
 if len(a[0])!=len(b):raise ValueError('matrix dimensions')
 return matrix([[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a])
