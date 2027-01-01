# SPDX-License-Identifier: GPL-3.0-or-later
"""Bind a bounded list of inputs to the nu_ VM. Policy files are identical to Home's."""
import functools
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'sdk'))
import nu_language as nu

FOLDER = HERE/'Assistant'
SHARED = FOLDER if (FOLDER/'auku_.nu').is_file() else HERE.parent/'shared/auku'
PROGRAMS = ('auku_', 'Route', 'Spoken', 'Mind', 'Personal', 'Learn', 'Routines', 'News',
            'Answer', 'Digest', 'Write', 'Translate', 'Pages', 'Phrasebook', 'Peers',
            'Desktop', 'Oidar')


@functools.lru_cache(maxsize=32)
def program(name):
    if name not in PROGRAMS:
        raise ValueError('Unknown program')
    path=FOLDER/(name+'.nu')
    if not path.is_file():
        path=SHARED/(name+'.nu')
    if name=='Oidar' and not path.is_file():
        path=HERE.parent/'oidar'/'nu'/'Oidar.nu'
    return path.read_text('utf8')


def source_with_inputs(source, values):
    head=[]
    # Escape all Unicode line separators too. VM operands are scalar JSON.
    for i,v in enumerate(values):
        if type(v) is bool:v=int(v)
        if type(v) not in (int,float,str): raise ValueError('Expected a scalar')
        head.extend(('push '+json.dumps(v,allow_nan=False,ensure_ascii=True),'store '+str(i)))
    return '\n'.join(head+[source])


def evaluate(source,*values,limit=25000):
    code=nu.compile_text(source_with_inputs(source,values))
    return nu.vm.run(nu.constants.unpack(nu.unpack(code)),limit=limit)


def call(name,*values):
    return evaluate(program(name),*values)


def normalize(text):
    return ' '.join(unicodedata.normalize('NFKC',text).casefold().replace('’',"'").split()).strip(' .?!')


@functools.lru_cache(maxsize=12)
def vocab(name,key):
    result={}
    for line in program(name).splitlines():
        if line.startswith('# @'+key+' '):
            _,_,ident,*words=line.split()
            result[int(ident)]=set(words)
    return result


def flags(name,text):
    terms=set(re.findall(r"[\w']+", normalize(text)))
    return [int(bool(terms & choices)) for _,choices in sorted(vocab(name,'topic').items())]


def news_request(text):
    parts=[s.replace("'","") for s in re.findall(r"[\w']+",normalize(text))]
    if not parts or len(parts)>32:return -1,''
    index={s:i for i,words in vocab('News','terms').items() for s in words}
    codes=[index.get(s,0) for s in parts]
    first=next((x for x in codes if x!=6),0)
    section=next((x-6 for x in codes if x>6),0)
    extra=[s for s,c in zip(parts,codes) if not c]
    conflict=bool(re.match(r'^(?:open (?!news\b)|write|build|summari[sz]e|translate|note|code|send|delete|play (?!news\b))',normalize(text)))
    result=call('News',0,first,1 in codes,2 in codes,3 in codes,5 in codes,4 in codes,section,conflict,len(parts),len(extra))
    return int(result[0]),' '.join(extra)


def route(message):
    if not message.strip() or len(message.encode())>4096 or '\0' in message:
        raise ValueError('Enter up to 4,096 bytes of text.')
    question=normalize(message)
    tokens=question.split()
    if tokens and tokens[0]=='please':
        tokens=tokens[1:]
        question=' '.join(tokens)
    ids={word:i for i,words in vocab('Route','word').items() for word in words}
    seq=[ids.get(t.strip(',.!?'),-1) for t in tokens]
    action,skip=call('Route',*(seq+[0]*4)[:4],len(seq),seq.count(11),seq.count(12),seq.count(13))
    specific=call('auku_',0,question,action)[0]
    section,query=news_request(question)
    build=re.match(r'^(?:build|make|create|write|plan)(?: me)?(?: an?| my)?(?: phone)? routine\b',question)
    saved=re.match(r'^(?:run|start)(?: my| the)? routine (.+)$',question)
    category=call('Routines',4,1,0,bool(saved),bool(build),0)[0]
    choice=call('Desktop',0,category,section,question,specific)[0]
    return choice,(' '.join(tokens[int(skip):]) if action==choice else question),section,query


def arithmetic_request(request):
    """Only numeric literals cross this boundary. Write.nu selects and emits the program."""
    if len(request)>512 or any(c in request for c in '\r\n\0;'):
        return None
    q=normalize(request).replace('−','-')
    prefix=(r'^(?:please )?(?:(?:write|make|create|generate|give)(?: me)?(?: some| a)? '
            r'(?:(?:nu_|nu) )?(?:code|program|script)(?: in nu_?)?(?: to| for| that)? )?'
            r'(?:(?:print|prints|output|show|calculate|compute|display) )?(?:the )?')
    q=re.sub(prefix,'',q,count=1)
    number=r'(-?[0-9]{1,7})'
    choices=(
        (1, r'(?:add |sum of )'+number+r' and '+number),
        (2, r'subtract '+number+r' from '+number),
        (3, r'(?:multiply |product of )'+number+r' (?:by|and) '+number),
        (4, r'divide '+number+r' by '+number))
    for op,expr in choices:
        match=re.fullmatch(expr,q)
        if match:
            a,b=map(int,match.groups())
            return (op,b,a) if op==2 else (op,a,b)
    match=re.fullmatch(number+r'(?:\s*([+\-*/×÷])\s*| (plus|minus|times|multiplied by|divided by|over|x) )'+number,q)
    if not match:return None
    left,sign,words,right=match.groups()
    kinds={'+':1,'plus':1,'-':2,'minus':2,'*':3,'×':3,'x':3,'times':3,'multiplied by':3,
           '/':4,'÷':4,'over':4,'divided by':4}
    return kinds[sign or words],int(left),int(right)


def code_example(request):
    expr=arithmetic_request(request)
    if expr:
        op,left,right=expr
        title,src,help_text=call('Write',5,op,str(left),str(right),right)
        if not src:raise ValueError(help_text)
        nu.compile_text(src)
        return title,src,help_text
    found=re.search(r'(?<![\w.])-?\d{1,8}(?![\w.])',request)
    number=int(found[0]) if found else -1
    args=[0,number,str(number)]+[0]*7+flags('Write',request)
    result=call('Write',*args)
    if len(result)!=3 or not result[1]:
        raise ValueError(str(result[-1]) if result and result[-1] else 'Try a Fibonacci sequence, factorial or countdown.')
    title,src,help_text=result
    nu.compile_text(src)
    return title,src,help_text


def quote(text):
    return text.replace('<|','< |').replace('|>','| >').replace('<think>','').replace('</think>','').replace('\x00',' ')


def prompt(system,text,history=()):
    chunks=['<|im_start|>system\n'+quote(system)+'<|im_end|>\n']
    for q,a in history[-2:]:
        chunks.extend(('<|im_start|>user\n'+quote(q)[:450]+'<|im_end|>\n',
                       '<|im_start|>assistant\n'+quote(a)[:640]+'<|im_end|>\n'))
    chunks.append('<|im_start|>user\n'+quote(text)+' /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n')
    data=''.join(chunks).encode()
    if not 0<len(data)<=12288:raise ValueError('Shorten the message or clear the conversation.')
    return data


def visible(text):
    text=text.rsplit('</think>',1)[-1].split('<think>',1)[0].split('<|',1)[0]
    return ''.join(x for x in text if x in '\t\n' or unicodedata.category(x)!='Cc').strip()
