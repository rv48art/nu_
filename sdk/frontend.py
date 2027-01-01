"""Restricted JS/C arithmetic-output frontend. Never evaluates host source."""
import re, ast, language5, constants, binding
def compile(source,dialect):
 if not isinstance(source,str) or len(source.encode())>32768: raise ValueError('source limit')
 if dialect=='python': return constants.pack(language5.compile(source))
 if dialect not in ('javascript','c','rust','java'): raise ValueError('dialect')
 # Deliberately only integer literals and +,-,* with parentheses; no implicit coercion.
 prefix={'javascript':'console.log','c':'print_int','rust':'println!','java':'System.out.println'}[dialect]
 lines=[]
 for statement in source.split(';'):
  if not statement.strip(): continue
  lead=r'"\{\}"\s*,\s*' if dialect=='rust' else ''
  m=re.fullmatch(r'\s*'+re.escape(prefix)+r'\s*\(\s*'+lead+r'([0-9+*() \t\r\n-]+)\)\s*',statement)
  if not m: raise ValueError('unsupported statement')
  expr=m[1].strip()
  if len(expr)>1024 or '**' in expr or '--' in expr or '++' in expr: raise ValueError('expression')
  tree=ast.parse(expr,mode='eval')
  def check(n):
   if isinstance(n,ast.Constant) and type(n.value)==int: v=n.value
   elif isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub): v=-check(n.operand)
   elif isinstance(n,ast.BinOp) and type(n.op) in (ast.Add,ast.Sub,ast.Mult):
    a,b=check(n.left),check(n.right);v=a+b if isinstance(n.op,ast.Add) else a-b if isinstance(n.op,ast.Sub) else a*b
   else: raise ValueError('expression')
   if not -2147483648<=v<=2147483647: raise ValueError('portable integer range')
   return v
  check(tree.body);lines.append('print('+expr+')')
 if not lines: raise ValueError('empty program')
 return constants.pack(language5.compile('\n'.join(lines)))
