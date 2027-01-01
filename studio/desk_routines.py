# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a phone-compatible nu_ program. The VM only returns reviewed data."""
from dataclasses import dataclass
import functools
import json
import re
import unicodedata
from desk_rules import call, normalize, nu


@dataclass(frozen=True)
class Action:
    index: int
    key: str
    label: str
    kind: str
    detail: str
    words: str


@dataclass(frozen=True)
class Step:
    action: Action
    arg: str

    @property
    def key(self):
        return self.action.key

    @property
    def line(self):
        return (self.key+' '+self.arg).strip()

    @property
    def title(self):
        s=self.arg
        if self.key=='timer':
            h,m=divmod(int(s),3600)
            m,r=divmod(m,60)
            s=' '.join(str(v)+' '+u for v,u in ((h,'h'),(m,'min'),(r,'s')) if v)
        if self.key=='shortcut':s=s.rsplit('|',1)[-1]
        if self.key in VARIABLE and s=='?':s='Ask each time'
        return self.action.label+('  ·  '+s if s else '')


@dataclass(frozen=True)
class Routine:
    source: str
    blob: bytes
    steps: tuple


VARIABLE=('sms','email','share','maps','search')
WORDS='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()
DIGITS={'a':1,'an':1,**{v:i for i,v in enumerate(WORDS)},
        **{v:i*10 for i,v in enumerate('thirty forty fifty sixty'.split(),3)}}
UNIT=re.compile(r'\s*(?:and +)?([0-9]{1,5})[ -]*(hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)(?=$|\s|\d)')
TIME=re.compile(r'^(?:at +|for +)?([0-9]{1,2})(?:[:. ]([0-9]{2}))?\s*(a\.?m\.?|p\.?m\.?)?$')
LENGTH=re.compile(r'^(?:(?:set|start|run) +)?(?:a |an )?(.+?)\s+timer$')
CUT=re.compile(r'[, ]+(?:and +)?then[, ]+|[, ]+(?:after that|followed by)[, ]+|\n+|;\s+| +and +(?=(?:open|launch|set|start|check|play|pause|resume|navigate|draft|show|take|save|share|add|dial|turn|send|call|buy|delete|pay|email|text|post|publish)\b)',re.I)
BUILD=re.compile(r'^(?:(?:build|make|create|write|program|set up|plan)(?: me)?(?: a| an| my)? (?:new )?(?:(?:nu_|nu|phone|new) )?(?:routine|automation|workflow|sequence|task|shortcut)|(?:routine|automate my phone|automate|automation|workflow|new routine))(?=$|[ :])[: ]*',re.I)
RUN=re.compile(r'^(?:(?:run|start|launch|do|use|begin)(?: my| the)? (?:routine|workflow|automation|task)\s+|run (?:my )?)(.+)$',re.I)
LEAD=re.compile(r'^(?:(?:hey |ok |okay )?auku(?:_| underscore)?\b[,! ]*|(?:can|could|would|will) you +|please +){1,3}',re.I)
TEXT=('note','show','sms','share','email','calendar')


def plain(s):
    return not any(unicodedata.category(x) in ('Cc','Cf','Zl','Zp','Cs') for x in s)


def units(s):
    # The Android side measures the length of Java strings in UTF-16 code units.
    return len(s.encode('utf-16-le'))//2


def require(good,msg):
    if not good:raise ValueError(msg)


@functools.lru_cache(maxsize=1)
def actions():
    values=call('Routines',0)
    require(len(values)==95,'Check the Routines.nu vocabulary.')
    return {values[i]:Action(i//5,*values[i:i+5]) for i in range(0,len(values),5)}


@functools.lru_cache(maxsize=1)
def local_actions():
    return frozenset(call('Desktop',4)[0].split('|'))


def validate(key,arg,count):
    require(key in actions(),'Choose a step in the action list.')
    a=actions()[key]
    require(isinstance(arg,str) and plain(arg) and arg.strip()==arg and len(arg.encode())<=1280,
            'Use plain text without hidden characters.')
    val=0
    size=units(arg)
    ok=bool(arg)
    if key in TEXT:pass
    elif key in ('maps','search','song'):ok=ok and size<=180
    elif key=='open':ok=ok and size<=96 and any(c.isalnum() for c in arg) and '://' not in arg
    elif key=='oidar':ok=size<=96
    elif key=='media':ok=arg in ('pause','resume','stop','next','previous')
    elif key in ('news','time'):ok=not arg
    elif key=='panel':ok=arg in ('wifi','bluetooth','cast','volume')
    elif key=='dial':ok=bool(re.fullmatch(r'\+?[0-9]{3,15}',arg))
    elif key=='shortcut':
        ok=bool(re.fullmatch(r'[A-Za-z0-9_.]{3,138}\|[0-9a-f]{64}\|[^|]{1,80}',arg))
        require(ok,'Choose the shortcut on the phone using Add step.')
    elif key=='timer':
        ok=bool(re.fullmatch('[1-9][0-9]{0,4}',arg))
        if ok:val=int(arg)
    elif key=='alarm':
        ok=bool(re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',arg))
        if ok:val=int(arg[:2])*60+int(arg[-2:])
    else:ok=False
    kind=call('Routines',2,a.index,size,ok,count,val)[0]
    require(kind==a.kind and kind!='reject','Check the details for '+a.label+'.')
    return Step(a,arg)


def numbers(raw):
    parts=re.sub(r'(?<=[a-z0-9])-(?=[a-z])',' ',raw.lower()).split()
    out=[]
    while parts:
        w=parts.pop(0)
        n=DIGITS.get(w,-1)
        if n>=20 and parts and 1<=DIGITS.get(parts[0],0)<=9:n+=DIGITS[parts.pop(0)]
        out.append(str(n) if n>=0 else w)
    return ' '.join(out)


def seconds(value):
    s=re.sub(r'^for +','',numbers(value)).replace('half 1 hour','30 minutes')
    pos=total=0
    while (m:=UNIT.match(s,pos)):
        total+=int(m[1])*{'h':3600,'m':60,'s':1}[m[2][0]]
        pos=m.end()
    require(pos==len(s) and 0<total<86400,'Try “timer 20 minutes” or “start a 30-second timer”.')
    return str(total)


def clock(value):
    s=numbers(value)
    if s in ('noon','midnight'):return '12:00' if s=='noon' else '00:00'
    m=TIME.fullmatch(s)
    require(m,'Use a clock time such as 7:30 am.')
    h=int(m[1])
    minute=int(m[2] or 0)
    require(h<24 and minute<60 and (not m[3] or 1<=h<=12),'Check the clock time.')
    if m[3]:h=h%12+12*(m[3][0]=='p')
    else:require(m[2],'Use am, pm or a 24-hour time.')
    return f'{h:02}:{minute:02}'


def split(text):
    text=text.replace('\r\n','\n').strip()
    require(0<units(text)<=1600,'Describe one to eight steps.')
    parts=[]
    quoted=False
    pos=i=0
    while i<len(text):
        c=text[i]
        if c in '"“”' and (not i or text[i-1]!='\\'):quoted=not quoted
        if not quoted and c in ' ,;\n' and (m:=CUT.match(text,i)):
            parts.append(text[pos:i])
            pos=i=m.end()
        else:i+=1
    require(not quoted,'Close the quotation marks.')
    require(not re.search(r'(?:^|\s)(?:then|after that|followed by)[, .!?]*$',text,re.I),'Add the next step.')
    require(len(parts)<8,'Choose up to eight steps.')
    return parts+[text[pos:]]


def phrase(raw,count):
    words=re.sub(r'^(?:[-*•] |\d+[.)] +|first[, ]+|please +)','',raw.strip(),flags=re.I)
    require(plain(words) and units(words)<=400,'Use one plain action per line.')
    words=re.sub(' +',' ',words)
    clean=re.sub(r' +please[.?!]*$','',words,flags=re.I).rstrip('.!? ')
    test=clean.lower().replace('’',"'")
    m=LENGTH.fullmatch(test)
    if m and not re.match('^(?:open|launch|show|note|share|draft|play|search) ',test):
        return validate('timer',seconds(m[1]),count)
    longest=0
    key=arg=''
    for action in actions().values():
        for trigger in action.words.split('|'):
            exact=trigger.startswith('=')
            token=trigger.lstrip('=')
            if len(token)<=longest or not (test==token or (not exact and test.startswith(token+' '))):continue
            key=action.key
            longest=len(token)
            arg='' if exact else (words if key in TEXT else clean)[longest:].strip()
            if key in VARIABLE and words[longest:]==' ?':arg='?'
    require(key,'I don’t know that action. Try an example or choose Add step.')
    if len(arg)>=2 and arg[0]+arg[-1] in ('""','“”'):arg=arg[1:-1].strip()
    if key=='timer':arg=seconds(arg)
    elif key=='alarm':arg=clock(arg)
    elif key=='open':
        arg=re.sub(r' +app$','',arg,flags=re.I)
        if arg.lower()=='music':arg='Oidar'
    elif key=='song':
        if re.search(r' (?:on|in) (?:oidar|rv48)$',arg,re.I):
            key,arg='oidar',re.sub(r' (?:on|in) (?:oidar|rv48)$','',arg,flags=re.I)
        elif arg.lower() in ('','oidar','music','ohdar','oydar','oider','oyder'):key,arg='oidar',''
    elif key=='media':arg='next' if test.startswith('skip') else test.split()[0]
    elif key=='panel':arg='bluetooth' if 'bluetooth' in test else 'wifi' if 'wi' in test else 'cast' if 'cast' in test else 'volume'
    elif key=='dial':arg=re.sub(r'[ ()-]','',arg)
    return validate(key,arg,count)


def write(steps):
    require(1<=len(steps)<=8,'Choose one to eight steps.')
    _,start,end=call('Routines',5)
    body=[]
    for step in steps:
        line=validate(step.key,step.arg,len(steps)).line
        body.append(call('Routines',1,json.dumps(line,ensure_ascii=False))[0])
    return start+''.join(body)+end


def compile_plan(source):
    require(isinstance(source,str) and '\0' not in source and units(source)<=8192 and len(source.encode())<=12288,
            'Keep this file within 8,192 characters and 12 KiB.')
    text=nu.notation(source,False)
    lines=[x.strip() for x in text.splitlines() if x.strip() and not x.lstrip().startswith('#')]
    require(3<=len(lines)<=17 and len(lines)%2==1 and lines[-1]=='halt','Use one to eight push and print pairs. Finish with halt.')
    expected=[]
    for line,output in zip(lines[:-1:2],lines[1:-1:2]):
        require(line.startswith('push "') and output=='print','Use a quoted push followed by print.')
        label=json.loads(line[5:])
        require(type(label) is str and plain(label),'Use a plain action.')
        expected.append(label)
    blob=nu.compile_text(source)
    result=nu.vm.run(nu.constants.unpack(nu.unpack(blob)),limit=100)
    require(result==expected,'Review the instructions again.')
    steps=[]
    for label in result:
        key,_,arg=label.partition(' ')
        step=validate(key,arg,len(result))
        require(label==step.line,'Remove extra spaces.')
        steps.append(step)
    return Routine(source,blob,tuple(steps))


def build(text,suggested=False):
    if suggested:
        text=re.sub(r'^~{3}[^\n]*\n|\n~{3}$','',text.strip().replace(chr(96)*3,'~~~'))
    parts=split(text)
    steps=[]
    for i,chunk in enumerate(parts):
        try:steps.append(phrase(chunk,len(parts)))
        except ValueError as e:raise ValueError(f'Step {i+1}  ·  {e}') from e
    return compile_plan(write(steps))


def gate(active,unlocked,approved,stopped,index,count,kind,ready,confirmed,elapsed):
    return call('Routines',3,active,unlocked,approved,stopped,index,count,kind,ready,confirmed,int(elapsed))[0]


def direct_request(raw,titles):
    q=LEAD.sub('',raw.strip())
    title=''
    names={normalize(t):t for t in titles}
    if (m:=BUILD.match(q)):
        q=q[m.end():].strip()
        label=re.match(r'^(?:called|named) +[“"]?(.{1,40}?)[”"]?(?:\s*[:,]\s*| +(?:to|that|which|for) +|$)(.*)$',q,re.I|re.S)
        if label:title,q=label[1].strip(),label[2].strip()
        return 'build',title,re.sub(r'^(?:to |that |which |for )','',q,flags=re.I)
    if (m:=RUN.match(q)):
        name=re.sub(r' +routine$','',m[1],flags=re.I)
        if normalize(name) in names or re.search(r'\b(?:routine|workflow|automation|task)\b',q,re.I):
            return 'saved',names.get(normalize(name),name),''
    if normalize(q).endswith(' routine'):
        name=re.sub(r'^(?:my |start my |start |run my |run |do my |do |begin |launch )?','',normalize(q))[:-8]
        if name in names:return 'saved',names[name],''
    if normalize(q) in ('routines','show routines','my routines','open routines','phone routines','tasks','routine builder'):
        return 'routines','',''
    if normalize(q) in ('my notes','saved notes','my saved notes','private notes','show notes','open notes','notes in auku_'):
        return 'notes','',''
    first=CUT.split(q,1)[0].strip()
    single=re.match(r'^(?:(?:set|start|run) (?:a |an )?(?:timer|alarm)\b|(?:timer|alarm|draft |sms draft|email draft|compose |navigate to|take me to|directions to|get directions to|show directions to|dial|save a note|note down|take a note|write a note saying|calendar event|add a calendar event|wake me (?:up )?at|play (?:on |in )?oidar|play rv48|share text|use shortcut)\b)',q,re.I)
    single=bool(single or (LENGTH.fullmatch(normalize(q)) and re.match('^(?:start|run|set|a |an |[0-9])',normalize(q))))
    multi=False
    if first!=q:
        try:phrase(first,1);multi=True
        except ValueError:pass
    result=call('Routines',4,1,False,False,multi,single)[0]
    return result,title,q
