"""Installable, pinned alias dictionaries; never execute external code."""
import hashlib,json,re
import directlex,lexicon

def canonical(obj): return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def digest(obj): return hashlib.sha256(canonical(obj)).hexdigest()
def validate(obj,expected):
 if not isinstance(obj,dict) or set(obj)!={'name','version','base','aliases'}: raise ValueError('schema')
 if not isinstance(obj['name'],str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}',obj['name']): raise ValueError('name')
 if type(obj['version']) is not int or obj['version']!=1 or obj['base']!=directlex.digest(6): raise ValueError('version/base')
 aliases=obj['aliases']; valid={c['id'] for c in directlex.registry(6)['commands']}|set(range(len(lexicon.NAMES)))
 if not isinstance(aliases,dict) or len(aliases)>256: raise ValueError('aliases')
 for name,op in aliases.items():
  if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.]{0,63}',name) or type(op) is not int or op not in valid: raise ValueError('alias')
 if digest(obj)!=expected: raise ValueError('dictionary digest')
 return dict(aliases)
def assemble(program,obj,expected):
 aliases=validate(obj,expected)
 if not isinstance(program,dict) or set(program)!={'constants','code'}: raise ValueError('program')
 rows=[]
 for row in program['code']:
  if not isinstance(row,list) or not row: raise ValueError('row')
  op=row[0]
  if isinstance(op,str) and op in aliases: op=aliases[op]
  rows.append([op,*row[1:]])
 return directlex.assemble(dict(version=6,dictionary=directlex.digest(6),constants=program['constants'],code=rows))
