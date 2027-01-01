# SPDX-License-Identifier: GPL-3.0-or-later
"""Package the nu_ Reader Studio as a local page. Requires the source tree only."""
import sys,hashlib,html,io,base64,json
from pathlib import Path
src=Path(__file__).resolve().parent
root=src.parent
sys.path.insert(0,str(root/'sdk'))
import nu_file as files
import nu_language as nu

def txt(name):
    return (src/name).read_text('utf8')

def b64(data):
    return base64.b64encode(data).decode('ascii')

def packed(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')

def edit(name,lock,changes):
    raw=(root/'studio/Create'/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=lock:
        raise ValueError(f'Check {name} and port the Reader Studio adapter before updating its pin')
    source=raw.decode('utf-8')
    for before,after in changes:
        if source.count(before)!=1:raise ValueError(before)
        source=source.replace(before,after)
    return source

def adapters():
    # Keep one VM, with bounded persistent scalar state for files. Each run gets a new Worker.
    vm=edit('machine.js','d42fc9c8395abef73f57175904c879422feb3426511b328ee2fcc05576a6c2be',[
        ('fields=[],maxSteps=80000','fields=[],maxSteps=80000,state=null,budget=null'),
        ('memory=new Map(fields.map((v,i)=>[i,v]))','memory=new Map(state||[])'),
        ('const number=x=>','fields.forEach((v,i)=>memory.set(i,v));\n    const number=x=>'),
        ('const [o,a,line]=program[pc++];','''const [o,a,line]=program[pc++];
      require(!budget||--budget.steps>=0,"This reader exceeds the total step limit.");'''),
        ('return out}', '''if(state){
        require(!stack.length,"Reader stack must be empty.");
        for (const [k,v] of memory) if(k>=512){require(scalar(v),"Store only scalar state at slots 512 and higher.");state.set(k,v)}
      }return out}'''),
        ('check(scalar(t),','''check(typeof t!=="string"||new TextDecoder().decode(new TextEncoder().encode(t))===t.replace(/^\\uFEFF/,""),"Use complete Unicode characters.");
        check(scalar(t),''')])
    codec=edit('container.js','368da63a6fb9ff2c12f6db9f7c9820688788f75d9e44796bf66e523be8476aec',[
        ('Small creator documents only.','Reader Studio adapter.'),
        ('{fatal:true}','{fatal:true,ignoreBOM:true}'),
        ('const t=Array.from','let t=Array.from'),
        ('.slice(0,40).join("");','.slice(0,96).join("");\n  while(bytes(t).length>200)t=Array.from(t).slice(0,-1).join("");t=t.trim();'),
        ('?"Project":t','?"Untitled":t'),
        ('Export up to 8 MiB from Create.', 'Choose up to 8 MiB.'),
        ('Restore this compressed project with nu_ Files, then open its JSON.','Use nu_ Files to restore this compressed file.'),
        ('PACK.types[ext]===kind&&','Object.hasOwn(PACK.types,ext)&&PACK.types[ext]===kind&&'),
        ('return {wrap,unwrap,read,bytes,title,limit}', 'return {wrap,unwrap,read,bytes,title,limit,magic,same,digest}')])
    return vm,codec

def samples():
    stock=root/'reader-apps/examples'
    selections={
        'Count':(stock/'Count.nu','lines','Colours.txt','Count colours'),
        'Table':(src/'Table.nu','lines','Studio.csv','Inspect CSV rows'),
        'Media':(src/'Media.nu','bytes','Yolk63.png','Read media details'),
        'Header':(root/'quick-read/Header.nu','bytes','Yolk63.png','Identify a file'),
        'Bytes':(stock/'Bytes.nu','bytes','Yolk63.png','Count byte blocks'),
        'Details':(stock/'Details.nu','info','Studio.csv','Read file details'),
        'Read':(root/'sdk/examples/Read.nu','lines','Studio.csv','Count lines and bytes'),
        'Compare':(root/'file-compare/Compare.nu','pair','Colours.txt','Compare two texts')}
    examples={}
    for name,(path,mode,file,label) in selections.items():
        program=path.read_text('utf8')
        nu.compile_text(program)
        examples[name]=dict(code=program,mode=mode,data=file,label=label)
    inputs={}
    for p in (src/'Studio.csv',src/'Yolk63.png',stock/'Colours.txt'):
        data=p.read_bytes()
        encoded=io.BytesIO()
        details=files.encode(io.BytesIO(data),encoded,p.name,len(data))
        inputs[p.name]=[dict(name=p.name,data=b64(data)),
                        dict(name=p.stem+'.'+details.suffix,data=b64(encoded.getvalue()))]
    return examples,inputs

def build():
    vm,codec=adapters()
    examples,inputs=samples()
    table=dict(types=files.EXT,suffix=files.SUFFIX,family=files.FAMILY,examples=examples,inputs=inputs)
    worker='"use strict";\n'+vm+'\nconst machine=nuMachine('+packed(nu.TOKENS)+');\n'+txt('run.js')
    script='"use strict";\n(()=>{\nconst PACK='+packed(table)+', WORKER='+packed(worker)+';\n'+codec+'\n'+txt('panel.js')+'\n})();\n'
    style=txt('studio.css').replace('@@FONT@@',b64((root/'sdk/fonts/NuMono-Regular.ttf').read_bytes()))
    def pin(text):return 'sha256-'+b64(hashlib.sha256(text.encode()).digest())
    page=txt('studio.html').replace('@@CSSPIN@@',pin(style)).replace('@@JSPIN@@',pin(script))
    page=page.replace('@@STYLE@@',style).replace('@@SCRIPT@@',script).replace('@@OFL@@',html.escape((root/'sdk/fonts/OFL.txt').read_text('utf8')))
    assert '@@' not in page and page.count('</script>')==page.count('</style>')==1
    return page.encode('utf8')

if __name__=='__main__':
    target=Path(sys.argv[1])
    if target.suffix.lower()!='.html':raise ValueError('Provide a fresh output .html path')
    raw=build()
    with target.open('xb') as f:f.write(raw)
    print(target.name,len(raw),hashlib.sha256(raw).hexdigest())
