"""nu_ engine units. A postfix expression compiler with multiple host targets.

Only token construction happens here. There is no eval, target interpreter,
subprocess, plugin loading, include path or file access during compilation.
The host compiler or runtime remains responsible for target type checking.
"""
from __future__ import annotations
import json
import re
from typing import NamedTuple

MAGIC=b"# @unit 1 "
TARGETS=frozenset("godot shader c cpp csharp python java kotlin aidl swift javascript typescript tsx html css xml shell powershell json lua rust".split())
MAX_INPUT=256<<20
MAX_OUTPUT=64<<20
JS={"javascript","typescript","tsx"}
COLON={"godot","python"}
EOL={"lf":"\n","crlf":"\r\n","cr":"\r","none":""}
# Larger numbers bind more tightly. The importer already retains the
# source language's explicit grouping, so only new programs need inference.
INFIX={
    "store":("=",1),"infer":(":=",1),"add-to":("+=",1),"sub-from":("-=",1),
    "scale-by":("*=",1),"divide-by":("/=",1),"mod-by":("%=",1),"and-into":("&=",1),
    "or-into":("|=",1),"xor-into":("^=",1),"shift-left-by":("<<=",1),"shift-right-by":(">>=",1),
    "floor-by":("//=",1),"power-by":("**=",1),"fallback":("??",2),"also":("&&",4),
    "either":("||",3),"bor":("|",5),"bxor":("^",6),"band":("&",7),
    "eq":("==",8),"ne":("!=",8),"same":("===",8),"different":("!==",8),
    "lt":("<",9),"le":("<=",9),"gt":(">",9),"ge":(">=",9),"in":("in",9),
    "is":("is",9),"as":("as",9),"instance":("instanceof",9),
    "shl":("<<",10),"shr":(">>",10),"ushr":(">>>",10),
    "add":("+",11),"sub":("-",11),"mul":("*",12),"div":("/",12),"mod":("%",12),
    "floor-div":("//",12),"pow":("**",14),"member":(".",18),"maybe":("?.",18),
    "deref":("->",18),"scope":("::",18),"pair":(":",1),"spread-to":("..",2),
    "annotate":(":",1),"matches":("=~",8),"lambda":("=>",1),
    "logic-and":("and",4),"logic-or":("or",3),
}
PREFIX={
    "neg":"-","pos":"+","invert":"~","not":"!","logical-not":"not",
    "await-value":"await","expand":"...","star":"*","addr":"&","inc":"++","dec":"--",
    "make":"new","unpack":"**","type-of":"typeof","delete-value":"delete",
}
POSTFIX={"then-inc":"++","then-dec":"--","assert-present":"!"}
PUNCT={
    "open":"(","close":")","list-open":"[","list-close":"]","block":"{","end":"}",
    "comma":",","term":";","colon":":","arrow":"->","maps":"=>","period":".",
    "dots":"...","at-sign":"@","question":"?","hash":"#","slash":"/",
    "escape":"\\","dollar":"$","tick":"\x60","quote":"\"","single-quote":"'","amp":"&",
}
KEYWORDS={
    "when":"if","otherwise":"else","or-when":"elif","each":"for","loop":"while",
    "until":"until","choose":"switch","match":"match","case":"case","default":"default",
    "leave":"break","skip":"continue","give":"return","produce":"yield","noop":"pass",
    "use":"import","from":"from","alias":"as","inherits":"extends","implements":"implements",
    "class":"class","iface":"interface","namespace":"namespace","module":"package",
    "publish":"export","raise":"raise","throw":"throw","try":"try","except":"except",
    "catch":"catch","finally":"finally","with":"with","assert":"assert","async":"async",
    "wait":"await","static":"static","public":"public","private":"private","protected":"protected",
    "final":"final","constant":"const","variable":"var","binding":"let","signal":"signal",
    "kind":"class_name","enum":"enum","using":"using","typedef":"typedef","struct":"struct",
    "synchronized":"synchronized","override":"override","throws":"throws","new":"new",
    "delete":"delete","do":"do","is-in":"in","self":"self","this":"this","super":"super",
    "nil":"null","yes":"true","no":"false","none":"None","true":"True","false":"False",
    "mutable":"mut","local":"local","event":"event","delegate":"delegate","internal":"internal",
    "abstract":"abstract","virtual":"virtual","unbound":"undefined","async-fn":"async",
}
LISTS={"args":("(",")"),"params":("(",")"),"vector":("[","]"),"values":("{","}"),"angles":("<",">")}
NUM=re.compile(r"(?:[0-9][A-Za-z0-9_.]*(?:[+-][0-9_]+)?|\.[0-9][0-9A-Za-z_]*(?:[+-][0-9_]+)?)\Z")
NAME=re.compile(r"[^\W\d][\w$]*\Z|\$[\w$]*\Z",re.UNICODE)
TOKEN=re.compile(r'([a-z-]*)"((?:[^"\\]|\\.)*)"|([^\s"]+)')
ALLOWED_STRINGS={"s":('"','"'),"q":("'","'"),"template":("\x60","\x60"),
                 "triple":('"""','"""'),"single-block":("'''","'''"),
                 "note":("",""),"text":("",""),"num":("",""),"punct":("",""),
                 "symbol":("",""),"escape-text":("",""),"doc":("","")}
class Expr(NamedTuple):
    parts:tuple
    prec:int=30

def fn_word(target):
    return {"python":"def","godot":"func","swift":"func","kotlin":"fun","rust":"fn",
            "powershell":"function","shell":"function","lua":"function"}.get(target,"function")

def words(target):
    return {**KEYWORDS,"fn":fn_word(target),"then":":" if target in COLON else "{"}

def _word_edge(c):
    return c=="_" or c=="$" or c.isalnum() or ord(c)>127

def gap(a,b,tight=False):
    if not a or not b:return ""
    if _word_edge(a[-1]) and _word_edge(b[0]):return " "
    if tight:return ""
    if a in {"(","[","{",".","::","->","?.","@","$","#","~","!"} or b in {")","]","}",",",";",":",".","::","?.","->"}:return ""
    if a in {"if","for","while","when","return","switch","else","case","catch","yield"}:return " "
    if b in {"(","["} and (a[-1] in "])" or _word_edge(a[-1])):return ""
    if a in {"++","--"} or b in {"++","--"}:return ""
    return " "

def _layout(parts,style):
    if not parts:return ""
    if style in ("","tight","flat"):
        if style=="flat":return "".join(parts)
        out=[parts[0]]
        for a,b in zip(parts,parts[1:]):
            out.extend((gap(a,b,style=="tight"),b))
        return "".join(out)
    # This optional layout contains spaces and tabs only. It never contains code.
    if not re.fullmatch(r"[0-9t]+",style):
        raise ValueError("invalid layout hints")
    if len(style)!=len(parts):return _layout(parts,"")
    return "".join(a+("\t" if b=="t" else " "*int(b)) for a,b in zip(parts,style))

def _tokens(line):
    pos=0
    while pos<len(line):
        if line[pos] in " \t":pos+=1;continue
        if line.startswith("##",pos):break
        match=TOKEN.match(line,pos)
        if not match:raise ValueError("malformed word")
        tag,quoted,word=match.groups()
        if quoted is not None:
            if tag not in ALLOWED_STRINGS:raise ValueError("unknown literal kind "+tag)
            val=json.loads('"'+quoted+'"')
            if tag=="punct" and (len(val)>16 or any(c.isalnum() or c.isspace() for c in val)):
                raise ValueError("invalid punctuation")
            if tag=="num" and not re.fullmatch(r"[-+a-zA-Z0-9_.]+",val):
                raise ValueError("invalid number")
            left,right=ALLOWED_STRINGS[tag]
            yield "",left+val+right
        else:yield word,None
        pos=match.end()
        if pos<len(line) and line[pos] not in " \t":raise ValueError("expected a space")

def _bracket(expr,prec,exact):
    if not exact and expr.prec<prec:return ("(",)+expr.parts+(")",)
    return expr.parts

def _pop(stack,n):
    if n<0 or n>len(stack):raise ValueError("expression stack underflow")
    if not n:return []
    values=stack[-n:];del stack[-n:]
    return values

def _join(values,sep=None):
    out=[]
    for i,expr in enumerate(values):
        if i and sep is not None:out.append(sep)
        out.extend(expr.parts)
    return tuple(out)

def compile_line(line,target,*,exact=False):
    prefix=line[:len(line)-len(line.lstrip(" \t"))]
    text=line[len(prefix):]
    if not text:return prefix
    stack=[];style=""
    advance=words(target)
    expect=None
    for word,literal in _tokens(text):
        if style:raise ValueError("layout must be last")
        if expect:
            if expect=="load" and not word.startswith("@"):raise ValueError("load expects a name")
            if expect=="push" and literal is None and not NUM.fullmatch(word):raise ValueError("push expects a literal")
            expect=None
        if literal is not None:
            stack.append(Expr((literal,)))
        elif word.startswith("|"):
            style=word[1:]
        elif word in ("push","load"):
            expect=word
        elif word.startswith("@"):
            if not NAME.fullmatch(word[1:]):raise ValueError("invalid binding")
            stack.append(Expr((word[1:],)))
        elif NUM.fullmatch(word):
            stack.append(Expr((word,)))
        elif word in advance:
            stack.append(Expr((advance[word],)))
        elif word in PUNCT:
            stack.append(Expr((PUNCT[word],)))
        elif word in INFIX:
            symbol,prec=INFIX[word]
            left,right=_pop(stack,2)
            a=_bracket(left,prec+(word=="pow"),exact)
            b=_bracket(right,prec+(prec>1 and word!="pow"),exact)
            stack.append(Expr(a+(symbol,)+b,prec))
        elif word in PREFIX or word in POSTFIX:
            value,=_pop(stack,1)
            parts=_bracket(value,13,exact)
            stack.append(Expr((PREFIX[word],)+parts if word in PREFIX else parts+(POSTFIX[word],),13))
        elif word=="par":
            x,=_pop(stack,1);stack.append(Expr(("(",)+x.parts+(")",)))
        elif word in ("select","select-if"):
            if word=="select":
                test,left,right=_pop(stack,3)
                parts=test.parts+("?",)+left.parts+(":",)+right.parts
            else:
                test,left,right=_pop(stack,3)
                parts=left.parts+("if",)+test.parts+("else",)+right.parts
            stack.append(Expr(parts,2))
        elif word in ("at","bind","bind-local","bind-const"):
            name,value=_pop(stack,2)
            if word=="at":
                parts=_bracket(name,18,exact)+("[",)+value.parts+("]",)
                stack.append(Expr(parts,18))
            else:
                intro=()
                if word=="bind-local" and target!="python":intro=("let" if target in JS else "var",)
                elif word=="bind-const" and target!="python":intro=("const",)
                stack.append(Expr(intro+name.parts+("=",)+value.parts,1))
        elif word in {"branch","until-false","return-value","eval"}:
            value,=_pop(stack,1)
            if word in {"branch","until-false"}:
                start=("if" if word=="branch" else "while",)
                parts=start+value.parts+(":",) if target in COLON else start+("(",)+value.parts+(")","{")
            else:
                parts=(("return",) if word=="return-value" else ())+value.parts+(() if target in COLON else (";",))
            stack.append(Expr(parts))
        elif ":" in word:
            op,_,arg=word.partition(":")
            if not re.fullmatch("[0-9]{1,7}",arg):raise ValueError("invalid arity")
            n=int(arg)
            items=_pop(stack,n)
            if op=="join":
                if not n:raise ValueError("empty join")
                stack.append(Expr(_join(items)))
            elif op in LISTS:
                left,right=LISTS[op]
                stack.append(Expr((left,)+_join(items,",")+(right,)))
            elif op in ("call","subscript","define"):
                name,=_pop(stack,1)
                left,right=("[","]") if op=="subscript" else ("(",")")
                parts=_bracket(name,18,exact)+(left,)+_join(items,",")+(right,)
                if op=="define":
                    if target not in COLON|JS|{"swift","kotlin"}:raise ValueError("use typed function declarations for this target")
                    parts=(fn_word(target),)+parts+(advance["then"],)
                stack.append(Expr(parts,18))
            else:raise ValueError("unknown operation "+op)
        else:raise ValueError("unknown nu_ unit word "+word[:72])
    if expect:raise ValueError("missing operand")
    return prefix+_layout(_join(stack),style)

def emit(data):
    if isinstance(data,str):data=data.encode("utf8")
    if len(data)>MAX_INPUT or not data.startswith(MAGIC):
        raise ValueError("expected a nu_ engine unit v1")
    header,_,body=data.partition(b"\n")
    terms=header[len(MAGIC):].decode("ascii").split()
    if not terms or terms[0] not in TARGETS:raise ValueError("unknown unit target")
    opts=set(terms[1:])
    if opts-{"exact","bom","lf","crlf","cr","no-final"} or len(opts&set(EOL))>1:
        raise ValueError("unknown unit option")
    eol=next((v for k,v in EOL.items() if k in opts),"\n")
    out=bytearray(b"\xef\xbb\xbf" if "bom" in opts else b"")
    rows=body.decode("utf8").replace("\r\n","\n").split("\n")
    if rows[-1]=="":rows.pop()
    for i,line in enumerate(rows):
        if line.lstrip(" \t").startswith("##"):continue
        end="" if i==len(rows)-1 and "no-final" in opts else eol
        if line.endswith((" !crlf"," !lf"," !cr"," !none")):
            line,_,other=line.rpartition(" !");end=EOL[other]
        try:
            row=compile_line(line,terms[0],exact="exact" in opts)
            out.extend(row.encode("utf8"));out.extend(end.encode("ascii"))
        except (ValueError,TypeError,IndexError,RecursionError) as e:
            raise ValueError(f"unit line {i+2}: {e}") from e
        if len(out)>MAX_OUTPUT:raise ValueError("target output limit exceeded")
    return bytes(out)
