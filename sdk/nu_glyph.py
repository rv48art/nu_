"""Deterministic SVG glyphs; visual aliases, not executable bytecode."""
import polymorph

def glyph(command_id):
    if type(command_id) is not int: raise ValueError('ID')
    row=next((r for r in polymorph.catalog() if r['id']==command_id),None)
    if row is None: raise ValueError('unknown command')
    family=row['family']; shapes=[]
    outlines={'linear':'M8 8H56','radial':'M32 4A28 28 0 1 1 31.9 4','matrix':'M4 4H60V60H4Z M4 32H60 M32 4V60','connected':'M4 4L60 60M60 4L4 60','geometric':'M32 3L61 60H3Z','nested':'M4 4H60V60H4Z M10 10H54V54H10Z','spatial':'M4 16L32 3L60 16V48L32 61L4 48Z M4 16L32 29L60 16 M32 29V61','hybrid':'M32 3Q60 3 60 32T32 61T4 32T32 3Z M4 32H60'}
    if family in outlines: shapes.append(f'<path d="{outlines[family]}" fill="none" stroke="black" stroke-width="1"/>')
    for i,b in enumerate(format(command_id if family=='binary' else command_id-256,'08b')):
        x=24+16*(i%2); y=14+12*(i//2)
        shapes.append(f'<circle cx="{x}" cy="{y}" r="3" fill="{"black" if b=="1" else "white"}" stroke="black"/>')
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'+''.join(shapes)+'</svg>'
