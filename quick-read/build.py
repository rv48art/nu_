"""Build the offline Quick Read page from the nu_ SDK, Create and local reader programs."""
# SPDX-License-Identifier: GPL-3.0-or-later
import sys, base64, json, hashlib, io, html
from pathlib import Path
src=Path(__file__).resolve().parent
root=src.parent
sys.path.insert(0,str(root/'sdk'))
import nu_file, nu_language as nu

def u64(data):
    return base64.b64encode(data).decode('ascii')

def source(name):
    return (src/name).read_text('utf8')

def emit(name,sha,edits):
    code=(root/'studio/Create'/name).read_bytes()
    if hashlib.sha256(code).hexdigest()!=sha:
        raise ValueError(f'Check {name} and port these generated host bindings before rebuilding.')
    code=code.decode('utf8')
    for old,new in edits:
        if code.count(old)!=1:raise ValueError(old)
        code=code.replace(old,new)
    return code

def build():
    # Allow repeated scalar events in trusted, bundled nu_ programs. Never evaluate a dropped file.
    vm=emit('machine.js','d42fc9c8395abef73f57175904c879422feb3426511b328ee2fcc05576a6c2be',[
        ('fields=[],maxSteps=80000','fields=[],maxSteps=80000,state=null'),
        ('memory=new Map(fields.map((v,i)=>[i,v]))','memory=new Map(state||[])'),
        ('const number=x=>','fields.forEach((v,i)=>memory.set(i,v));\n    const number=x=>'),
        ('return out}', '''if(state){
        require(!stack.length,"Reader stack must be empty.");
        for (const [k,v] of memory) if(k>=512){require(scalar(v),"Scalar reader state only.");state.set(k,v)}
      }return out}''')])
    # Full file titles and UTF-8 round trips, including rejection of embedded BOM in metadata.
    codec=emit('container.js','368da63a6fb9ff2c12f6db9f7c9820688788f75d9e44796bf66e523be8476aec',[
        ('Small creator documents only.','Quick Read binding.'),
        ('{fatal:true}','{fatal:true,ignoreBOM:true}'),
        ('const t=Array.from','let t=Array.from'),
        ('.slice(0,40).join("");','.slice(0,96).join("");\n  while(bytes(t).length>200)t=Array.from(t).slice(0,-1).join("");t=t.trim();'),
        ('?"Project":t','?"Untitled":t'),
        ('Export up to 8 MiB from Create.', 'Choose a file up to 8 MiB.'),
        ('Restore this compressed project with nu_ Files, then open its JSON.', 'Use the nu_ Files app to restore this compressed file.'),
        ('PACK.types[ext]===kind&&','Object.hasOwn(PACK.types,ext)&&PACK.types[ext]===kind&&'),
        ('return {wrap,unwrap,read,bytes,title,limit}', 'return {wrap,unwrap,read,bytes,title,limit,magic,same,digest}')])
    demo=(root/'reader-apps/examples/Colours.txt').read_bytes()
    other=io.BytesIO()
    nu_file.encode(io.BytesIO(demo),other,'Colours.txt',len(demo))
    assert hashlib.sha256(other.getvalue()).hexdigest()=='31b1a3c1984da26bc95c944b5f457a241d0fa059457484d9742903fa56a8efdc'
    programs={'Header':source('Header.nu'),'Read':(root/'sdk/examples/Read.nu').read_text('utf8'),
              'Count':(root/'reader-apps/examples/Count.nu').read_text('utf8'),'Export':(root/'sdk/Files/Export.nu').read_text('utf8')}
    for code in programs.values():nu.compile_text(code)
    table=dict(tokens=nu.TOKENS,types=nu_file.EXT,suffix=nu_file.SUFFIX,family=nu_file.FAMILY,labels=nu_file.LABEL,
               programs=programs,examples=[u64(demo),u64(other.getvalue())])
    pack=json.dumps(table,ensure_ascii=True,sort_keys=True,separators=(',',':')).replace('<','\\u003c')
    script='"use strict";\n(()=>{\nconst PACK='+pack+';\n'+vm+'\n'+codec+'\n'+source('read.js')+'\n})();\n'
    style=source('read.css').replace('@@FACE@@',u64((root/'sdk/fonts/NuMono-Regular.ttf').read_bytes()))
    def pin(s):return 'sha256-'+u64(hashlib.sha256(s.encode('utf8')).digest())
    page=source('index.html').replace('@@CSSPIN@@',pin(style)).replace('@@JSPIN@@',pin(script))
    page=page.replace('@@STYLE@@',style).replace('@@SCRIPT@@',script).replace('@@OFL@@',html.escape((root/'sdk/fonts/OFL.txt').read_text('utf8')))
    assert '@@' not in page and page.count('</script>')==1 and page.count('</style>')==1
    return page.encode('utf8')

if __name__=='__main__':
    dest=Path(sys.argv[1])
    if dest.suffix.lower()!='.html':raise ValueError('Provide a fresh output .html path')
    with dest.open('xb') as f:f.write(build())
    print(dest,dest.stat().st_size,hashlib.sha256(dest.read_bytes()).hexdigest())
