"""Generate and execute the offline nu_ symbol handbook."""
import html
import json
import math
from pathlib import Path
import nu_language as n

def push(v):
    if isinstance(v,list):
        return ''.join(push(x) for x in v)+f'array {len(v)}\n'
    return 'push '+json.dumps(v)+'\n'

def examples():
    cases={}
    def add(name,args,result,indices=()):
        code=''.join(push(x) for x in args)+name+'\n'
        code+=''.join(push(i)+'index\n' for i in indices)
        cases[name]=(code+'print\nhalt',result)
    for name,value in zip('add sub mul div mod lt eq le gt ge ne true_div'.split(),
                          [11,5,24,2,2,0,0,0,1,1,1,8/3]):
        add(name,[8,3],value)
    for name,args,value in [
        ('sqrt',[9],3),('sin',[0],0),('cos',[0],1),('index',[[3,6],1],6),('len',[[2,4,8]],3),
        ('square',[-5],25),('hypot',[3,4],5),('sum3',[2,3,4],9),('mean2',[4,8],6),
        ('abs',[-9],9),('min2',[3,5],3),('max2',[3,5],5),('clamp',[10,1,7],7),
        ('distance2',[0,0,3,4],5),('text_equal',['hi','hi'],1),('array_sum',[[2,4,6]],12),
        ('dot2',[1,2,3,4],11),('distance3',[1,1,1,3,4,7],7),
        ('array_mean',[[1,2,3]],2),('array_min',[[1,2,3]],1),('array_max',[[1,2,3]],3),
        ('array_variance',[[1,3]],1),('dot3',[1,2,3,4,5,6],32),('relu',[-3],0),
        ('sigmoid',[0],0.5),('arc:relu-square',[4],16),('arc:square-sqrt',[-3],3),
        ('wave:sum3-relu',[2,-5,1],0),('wave:dot3-relu',[1,2,3,4,5,6],32),
        ('ring:mean-relu',[[2,4,6]],4)]:
        add(name,args,value)
    add('cross3',[[1,0,0],[0,1,0]],1,[2])
    add('normalize3',[[3,4,0]],.6,[0])
    add('softmax',[[2,2]],.5,[1])
    add('matmul',[[[2,3]],[[4],[5]]],23,[0,0])
    add('transpose',[[[1,2],[3,4]]],3,[0,1])
    for name,src in {
        'const':'const 7','halt':'push 7','print':'push 7',
        'pop':'push 7|push 5|pop','array':'push 7|array 1|push 0|index',
        'load':'push 7|store 0|load 0','store':'push 7|store 0|load 0',
        'jump':'jump next|push 2|halt|next:|push 7',
        'jz':'push 0|jz next|push 2|halt|next:|push 7',
        'setindex':'push 1|array 1|store 0|load 0|push 0|push 7|setindex|load 0|push 0|index'
    }.items():cases[name]=(src.replace('|','\n')+'\nprint\nhalt',7)
    for name in ('call','ret'):
        cases[name]=('call value\nprint\nhalt\nvalue:\npush 7\nret',7)
    for alias,i in n.geo.PATTERNS.items():
        name=n.BY_ID[i]
        source,result=cases[name]
        cases[alias]=('\n'.join(alias if s==name else s for s in source.splitlines()), result)
    return cases

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>nu_ OS / Symbol reference</title>
<style>
@font-face {font-family:"nu_ Mono";src:url("fonts/NuMono-Regular.ttf") format("truetype")}
:root {color-scheme:dark;--text:#fff;--ui:#fff;--card:#111;--edge:#303030}
* {box-sizing:border-box}
body {margin:auto;padding:clamp(16px,4vw,48px);max-width:1312px;background:#000;
      color:var(--text);font:16px/1.5 "nu_ Mono",monospace;accent-color:var(--ui)}
header,.toolbar,.controls,label,.identity {display:flex;align-items:center;gap:12px}
header,.toolbar,.controls {flex-wrap:wrap;justify-content:space-between}
header {border-bottom:1px solid var(--edge);padding-bottom:18px}
header strong {font-size:23px;letter-spacing:-.7px}
header b,svg,summary::marker {color:var(--ui)}
h1 {font-size:clamp(30px,5vw,46px);line-height:1.15;letter-spacing:-1.3px;margin:32px 0 10px}
p {margin:0 0 24px}
.controls {gap:8px}
label,button,input,section {background:var(--card);border:1px solid var(--edge);border-radius:10px}
label,button,input {font:inherit;color:inherit;padding:9px 13px}
label,button {font-size:14px;height:40px;cursor:pointer}
input[type=color] {width:23px;height:23px;padding:0;cursor:pointer;border:none;background:none}
input[type=color]::-webkit-color-swatch-wrapper {padding:0}
input[type=color]::-webkit-color-swatch {border:1px solid #888;border-radius:6px}
button:hover,label:hover,section:has(details[open]) {border-color:var(--ui)}
:focus-visible {outline:2px solid var(--ui);outline-offset:3px}
.toolbar {margin-bottom:20px}
input[type=search] {flex:1;min-width:min(100%,210px);appearance:none;padding:12px 16px}
input::placeholder {color:#aaa}
output,small {font:14px "nu_ Mono",monospace}
main {display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,258px),1fr));
      gap:14px;align-items:start}
section {padding:18px;border-radius:14px}
svg {width:54px;height:54px;flex-shrink:0}
.identity {overflow-wrap:anywhere}
small {display:block;margin-top:12px}
summary {cursor:pointer;margin-top:15px;padding-top:12px;border-top:1px solid var(--edge);font-size:14px}
pre {font-family:"nu_ Mono",monospace;padding:14px;background:#000;border-radius:8px;overflow:auto;line-height:1.5}
::selection {color:#000;background:var(--ui)}
</style>
</head>
<body>
<header>
<strong><b>nu_</b> OS</strong>
<div class="controls" role="group" aria-label="Reference colours">
<label>Text <input type="color" id="text" value="#ffffff" title="Text colour"></label>
<label>UI <input type="color" id="ui" value="#ffffff" title="UI and symbol colour"></label>
<button id="reset" type="button" aria-label="Reset both colours">Reset</button>
</div>
</header>
<h1>Symbol reference</h1>
<p>59 commands and 25 aliases. Open an example, copy it into Studio and press Ctrl + Enter.</p>
<div class="toolbar">
<input id="search" type="search" aria-label="Filter symbols" placeholder="Search names or IDs">
<output id="count" for="search">84 symbols</output>
</div>
<main>
"""

FOOTER = """
</main>
<script>
const byId = id => document.getElementById(id);
const cards = [...document.querySelectorAll('section')];
byId('search').addEventListener('input', event => {
    const term = event.target.value.trim().toLowerCase();
    let count = 0;
    for (const card of cards) {
        card.hidden = !card.dataset.key.includes(term);
        if (!card.hidden) count++;
    }
    byId('count').textContent = count + (count === 1 ? ' symbol' : ' symbols');
});

// Brighten dark choices until text and symbols remain readable on charcoal.
function readable(hex) {
    const rgb = hex.slice(1).match(/../g).map(c => parseInt(c,16));
    const linear = c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4;
    for (let step = 0; step <= 100; step++) {
        const adjusted = rgb.map(c => Math.round(c + (255 - c) * step / 100));
        const [r,g,b] = adjusted.map(c => linear(c / 255));
        if (.2126*r + .7152*g + .0722*b >= .23) return 'rgb(' + adjusted.join(',') + ')';
    }
}

for (const name of ['text','ui']) {
    const input = byId(name);
    const key = 'nu.symbols.' + name;
    const apply = () => document.documentElement.style.setProperty('--' + name, readable(input.value));
    try {
        const saved = localStorage.getItem(key);
        if (/^#[0-9a-f]{6}$/i.test(saved)) input.value = saved;
    } catch { /* Local file storage may be disabled. */ }
    apply();
    input.addEventListener('input', apply);
    input.addEventListener('change', () => {
        apply();
        try { localStorage.setItem(key, input.value); } catch {}
    });
    byId('reset').addEventListener('click', () => {
        input.value = '#ffffff';
        apply();
        try { localStorage.removeItem(key); } catch {}
    });
}
</script>
</body>
</html>
"""

def generate():
    data=examples()
    cards=[]
    for name in [*n.CURVES,*[k for k in n.NAMES if k not in n.CURVES],*n.geo.PATTERNS]:
        source,expected=data[name]
        raw=n.minimize(n.compile_text(source))
        for native in (False,True):
            result=n.execute(raw,native)
            if len(result)!=1 or not math.isclose(float(result[0]),expected):
                raise ValueError((name,result,expected))
        i=n.TOKENS[name]
        svg = n.glyph(name).replace('black','currentColor').replace('white','#111')
        svg = svg.replace('<svg ', '<svg aria-hidden="true" ')
        title = html.escape(name)
        command = html.escape(n.BY_ID[i])
        cards.append(
            f'<section data-key="{title} {i} {command}">'
            f'<div class="identity">{svg}<strong>{title}</strong></div>'
            f'<small>ID {i} &nbsp; / &nbsp; {command}</small>'
            f'<details><summary>View example</summary><pre>{html.escape(source)}</pre>'
            f'Output &nbsp; <b>{expected:g}</b></details></section>'
        )
    Path(__file__).with_name('Symbols.html').write_text(PAGE+'\n'.join(cards)+FOOTER,encoding='utf-8')
    print(len(cards),'symbol examples passed on Python and native C')

if __name__=='__main__':generate()
