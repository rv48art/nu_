"""Independent geometric aliases for existing direct VM commands."""
import directlex
ROWS=tuple(directlex.registry(6)['commands'])
SHAPES=('triangle','square','pentagon','hexagon','octagon')
STROKES=('horizontal','vertical','diagonal','cross','ring')
PATTERNS={f'{SHAPES[i//5]}:{STROKES[i%5]}':r['id'] for i,r in enumerate(ROWS)}

def resolve(pattern):
    if not isinstance(pattern,str) or pattern not in PATTERNS: raise ValueError('unknown geometric pattern')
    return PATTERNS[pattern]

def glyph(pattern):
    import math
    resolve(pattern)
    shape,stroke=pattern.split(':')
    n=(3,4,5,6,8)[SHAPES.index(shape)]
    points=' '.join(f'{32+27*math.sin(2*math.pi*i/n):.3f},{32-27*math.cos(2*math.pi*i/n):.3f}' for i in range(n))
    inner={'horizontal':'<path d="M22 32H42"/>','vertical':'<path d="M32 22V42"/>','diagonal':'<path d="M25 25L39 39"/>','cross':'<path d="M22 32H42M32 22V42"/>','ring':'<circle cx="32" cy="32" r="8"/>'}[stroke]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><g fill="none" stroke="black" stroke-width="2"><polygon points="{points}"/>{inner}</g></svg>'

def assemble(spec):
    if spec.get('version')!=6 or spec.get('dictionary')!=directlex.digest(6): raise ValueError('dictionary mismatch')
    rows=[]
    for row in spec['code']:
        if not isinstance(row,list) or not row: raise ValueError('row')
        if isinstance(row[0],str) and ':' in row[0]:
            if len(row)!=1: raise ValueError('arity')
            rows.append([resolve(row[0])])
        else: rows.append(row)
    return directlex.assemble(dict(spec,code=rows))
