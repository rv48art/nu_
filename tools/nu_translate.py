"""Import existing engine sources as editable postfix nu_ unit programs.
Tree-sitter is an import-time tool only. The compiler in sdk/nu_unit.py
runs independently from the original project and these grammars.
"""
from __future__ import annotations
from functools import lru_cache
import importlib
import json
import re
from collections import Counter
import nu_unit as nu

PUNCT={v:k for k,v in nu.PUNCT.items()}
INFIX={v:k for k,(v,p) in nu.INFIX.items()}
PREFIX={v:k for k,v in nu.PREFIX.items()}
POSTFIX={v:k for k,v in nu.POSTFIX.items()}
KEYWORDS={v:k for k,v in nu.KEYWORDS.items()}
KEYWORDS["async"]="async"
QUOTES={'"':"s","'":"q","\x60":"template",'"""':"triple","'''":"single-block"}
BINARY=set("""binary_operator binary_expression boolean_operator comparison_operator assignment augmented_assignment
assignment_expression augmented_assignment_expression default_parameter keyword_argument pair variable_declarator
init_declarator member_expression member_access_expression attribute field_access field_expression binary binary_expr
type_cast infix_expression additive_expression multiplicative_expression range_expression comparison_expression
relational_expression equality_expression logical_and_expression logical_or_expression disjunction conjunction
assignment_pattern typed_parameter typed_default_parameter type_test lambda_expression arrow_function member_access
named_expression expression_pair key_value_pair member_binary_expression augmented_assignment_statement
dictionary_pair dictionary_pair_key_value""".split())
UNARY=set("""unary_operator unary_expression prefix_unary_expression not_operator update_expression await await_expression
pointer_expression spread_element new_expression argument_splat prefix_expression prefix_unary_operator unary""".split())
CALL=set("call attribute_call function_call call_expression invocation_expression method_invocation".split())
ARRAY=set("list array array_literal expression_list list_literal array_expression array_creation_expression array_initializer list_expression".split())
OBJECT=set("dictionary object object_literal initializer_list set dictionary_literal".split())
PARAMS=set("parameters formal_parameters parameter_list lambda_parameters formal_parameter_list".split())
ARGS=set("arguments argument_list value_arguments subscript_arguments bracketed_argument_list".split())
QUOTED=set("string string_literal character_literal string_value char_literal raw_string_literal interpreted_string_literal verbatim_string_literal line_string_literal multi_line_string_literal string_name node_path".split())
LISTLIKE=ARGS|PARAMS|ARRAY|OBJECT|{"tuple"}
REWRITE=BINARY|UNARY|CALL|LISTLIKE|set("""parenthesized_expression parenthesized subscript subscript_expression
element_access_expression array_access index_expression postfix_unary_expression ternary_expression conditional_expression
if_expression ternary_operator return_statement variable_statement const_statement""".split())
LEX=re.compile(r'''[ \t\r\n]+|"(?:[^"\\\r\n]++|\\[^\r\n])*"|'(?:[^'\\\r\n]++|\\[^\r\n])*'|[^\W\d][\w$]*|\$[\w$]*|(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?[A-Za-z0-9_]*|(?:===|!==|=>|:=|::|==|!=|>=|<=|\+=|-=|\*=|/=|->|\+\+|--|\|\||&&|\.\.\.|\*\*)|.''',re.UNICODE)
DATA=re.compile(r'''[ \t\r\n]+|"(?:[^"\\]++|\\.)*"|-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|true|false|null|.''')

@lru_cache(maxsize=24)
def parser(target):
    import tree_sitter as ts
    mod={"godot":"gdscript","shader":"c","csharp":"c_sharp","aidl":"java","tsx":"typescript","shell":"bash"}.get(target,target)
    fn={"typescript":"language_typescript","xml":"language_xml","tsx":"language_tsx"}.get(target,"language")
    language=ts.Language(getattr(importlib.import_module("tree_sitter_"+mod),fn)())
    return ts.Parser(language)

def quote(tag,s):
    return tag+json.dumps(s,ensure_ascii=False)

def literal(s):
    if s and s[0] in QUOTES:
        for mark in ('"""',"'''",s[0]):
            if len(s)>=len(mark)*2 and s.startswith(mark) and s.endswith(mark):
                return quote(QUOTES[mark],s[len(mark):-len(mark)])
    return None

def height(words):
    h=0
    for word in words:
        if word in nu.INFIX or word in {"at","bind","bind-local","bind-const"}:h-=1
        elif word in nu.PREFIX or word in nu.POSTFIX or word in {"par","return-value","eval","branch","until-false"}:pass
        elif word in {"select","select-if"}:h-=2
        elif ":" in word and '"' not in word:
            op,n=word.split(":",1)
            h+=(0 if op in ("define","call","subscript") else 1)-int(n)
        else:h+=1
    return h

class Translator:
    def __init__(self,data,target):
        self.target=target
        self.special={**KEYWORDS,nu.fn_word(target):"fn"}
        self.stats=Counter()
        self.rows=[]
        self.clear()
        if data.startswith(b"\xef\xbb\xbf"):
            self.bom=True;data=data[3:]
        else:self.bom=False
        self.src=data
        self.i=0
        self.style=max(("\r\n","\n","\r"),key=lambda x:data.count(x.encode())-(data.count(b"\r\n") if x!="\r\n" else 0))
        if not (b"\n" in data or b"\r" in data):self.style="\n"
        self.noend=not data.endswith((b"\n",b"\r"))
    def clear(self):
        self.raw=[]
        self.ops=[]
        self.before=[]
        self.pending=""
    def flush(self,ending):
        if not self.raw:
            row=self.pending
        else:
            lead=self.before[0]
            row=lead+" ".join(self.ops)
            lengths=self.before[1:]+[self.pending]
            if any(lengths):
                tight=True;normal=True
                for a,b,w in zip(self.raw,self.raw[1:],lengths):
                    if nu.gap(a,b)!=w:normal=False
                    if nu.gap(a,b,True)!=w:tight=False
                    if not tight and not normal:break
                if not normal or lengths[-1]:
                    if tight and not lengths[-1]:row+=" |tight"
                    else:
                        hint="".join("t" if item=="\t" else str(len(item)) for item in lengths)
                        row+=" |"+hint
            elif any(nu.gap(a,b) for a,b in zip(self.raw,self.raw[1:])):
                row+=" |flat"
        if ending and ending!=self.style:
            row+=" !"+next(k for k,v in nu.EOL.items() if v==ending)
        self.rows.append(row)
        self.clear()
    def atom(self,s,word):
        self.before.append(self.pending);self.pending=""
        self.raw.append(s);self.ops.append(word)
    def space(self,w):
        if not w:return
        if w in (" ","\t") and not self.pending:self.pending=w;return
        for match in re.finditer(r"\r\n|[\n\r]|[ \t]+|[^ \t\r\n]+",w):
            piece=match.group(0)
            if piece[0] in "\r\n":self.flush(piece);continue
            if piece[0] in " \t":
                self.pending+=piece
                if self.raw and (len(self.pending)>9 or "\t" in self.pending and len(self.pending)>1):
                    ws=self.pending;self.pending=""
                    self.atom(ws,quote("text",ws))
            else:self.lex(piece)
    def token(self,s,typ=""):
        if not s:return
        if s in PUNCT:word=PUNCT[s]
        elif s in self.special:word=self.special[s]
        elif nu.NAME.fullmatch(s):word="@"+s
        elif nu.NUM.fullmatch(s):word=s
        elif s[0] in QUOTES and (word:=literal(s)) is not None:pass
        elif s.startswith("-") and nu.NUM.fullmatch(s[1:]):word=quote("num",s)
        elif s.startswith(("/*","//","<!--")) or "comment" in typ:word=quote("note",s)
        elif len(s)<=16 and not any(c.isalnum() or c.isspace() for c in s):word=quote("punct",s)
        elif typ in ("text","plain_text","raw_text","CharData","CDATA","doctype","string_content","string_fragment",
                    "string_text","attribute_value","quoted_attribute_value","string_value","escape_sequence",
                    "heredoc_body","regex_pattern","template_chars","literal_content","system_lib_string"):
            word=quote("text",s)
        elif "identifier" in typ or typ in ("name","tag_name","property_name","attribute_name","node_path","node_path_string",
                     "variable_name","string_name","command_name","file_descriptor","Name","color_value"):
            word=quote("symbol",s)
        elif typ and len(s)>1:
            self.lex(s);return
        else:word=quote("symbol",s)
        self.atom(s,word)
    def lex(self,s,pattern=LEX):
        for m in pattern.finditer(s):
            item=m.group(0)
            if item[0] in " \r\n\t":self.space(item)
            else:self.token(item)
    def consume(self,start,end,typ):
        if end<=self.i:return
        if start>self.i:
            gap=self.src[self.i:start].decode("utf8")
            self.space(gap)
        start=max(self.i,start)
        self.i=end
        if end<=start:return
        s=self.src[start:end].decode("utf8")
        if typ=="comment" or typ.endswith("_comment"):
            self.atom(s,quote("note",s))
        elif s.strip(" \t\r\n")=="" and typ not in ("string_content","string_fragment","CharData"):
            self.space(s)
        elif typ in QUOTED and (lit:=literal(s)) is not None:self.atom(s,lit)
        elif typ=="template_string" and (lit:=literal(s)) is not None:self.atom(s,lit)
        elif typ=="raw_text" and self.target=="html":
            self.stats["embedded"]+=1
            self.lex(s)
        else:self.token(s,typ)
    def rewrite(self,typ,items,pos,counts):
        # Reorder operands into the nu_ stack. Delimiters, precedences and
        # operation symbols are supplied by the backend, not literal source blobs.
        if len(items)<2 or any(n<=0 for n in counts):return
        starts=[pos]
        for n in counts:starts.append(starts[-1]+n)
        if starts[-1]!=len(self.ops):return
        def piece(i):
            return self.src[items[i].start_byte:items[i].end_byte]
        def op(i):
            return self.ops[starts[i]:starts[i+1]]
        def one(i):
            part=op(i)
            h=height(part)
            if h>1:part.append("join:"+str(h))
            return part
        def save(parts,key):
            self.ops[pos:]=parts
            self.stats[key]+=1
        n=len(items)
        if typ in BINARY and n==3:
            symbol=piece(1).decode("utf8")
            if symbol in INFIX:
                save(one(0)+one(2)+[INFIX[symbol]],"binary")
                return
        if typ in {"attribute","member_expression","member_access_expression"} and n>=3 and n%2==1 and all(piece(i)==b"." for i in range(1,n,2)):
            out=one(0)
            for i in range(2,n,2):out+=one(i)+["member"]
            save(out,"members");return
        if typ in UNARY and n==2 and piece(0).decode("utf8") in PREFIX:
            save(one(1)+[PREFIX[piece(0).decode("utf8")]],"unary");return
        if typ in {"postfix_unary_expression","update_expression"} and n==2 and piece(1).decode("utf8") in POSTFIX:
            save(one(0)+[POSTFIX[piece(1).decode("utf8")]],"unary");return
        if n==3 and typ in ("parenthesized_expression","parenthesized") and piece(0)==b"(" and piece(2)==b")":
            save(one(1)+["par"],"par");return
        if typ in CALL and n>=2 and self.ops[-1].startswith("args:") and items[-1].type in ARGS:
            head=one(0)
            if n==4 and piece(1) in (b".",b"->",b"::"):head+=one(2)+[INFIX[piece(1).decode()]]
            elif n!=2:return
            save(head+op(n-1)[:-1]+["call:"+self.ops[-1].split(":")[1]],"calls");return
        if typ in LISTLIKE:
            group="params" if typ in PARAMS else "args"
            if typ in ARRAY or typ=="subscript_arguments" or typ=="bracketed_argument_list":group="vector"
            if typ in OBJECT:group="values"
            left,right=nu.LISTS[group]
            if not (piece(0)==left.encode() and piece(-1)==right.encode()):return
            if n==2 or n%2 and all(piece(i)==b"," for i in range(2,n-1,2)):
                values=[]
                for i in range(1,n-1,2):values.extend(one(i))
                save(values+[group+":"+str((n-1)//2)],"collections");return
        if typ in {"subscript","subscript_expression","array_access","element_access_expression","index_expression"}:
            if n==4 and piece(1)==b"[" and piece(3)==b"]":save(one(0)+one(2)+["at"],"index")
            elif n==2 and self.ops[-1].startswith("vector:"):
                save(one(0)+op(1)[:-1]+["subscript:"+self.ops[-1].split(":")[1]],"index")
            return
        if typ in ("conditional_expression","ternary_expression","if_expression","ternary_operator") and n==5:
            if piece(1)==b"?" and piece(3)==b":":save(one(0)+one(2)+one(4)+["select"],"conditional")
            elif piece(1)==b"if" and piece(3)==b"else":save(one(2)+one(0)+one(4)+["select-if"],"conditional")
            return
        if typ in ("variable_statement","const_statement") and n==4 and piece(2)==b"=" and piece(0) in (b"var",b"const"):
            save(one(1)+one(3)+["bind-const" if piece(0)==b"const" else "bind-local"],"bindings");return
        if typ=="return_statement" and (n==2 and self.target in nu.COLON or n==3 and self.target not in nu.COLON and piece(2)==b";") and piece(0)==b"return":
            save(one(1)+["return-value"],"returns")
    def visit(self,node,depth=0):
        self._visit(node,depth)
        # Some grammars omit a terminal inside a named token (for example
        # the RGB digits in a CSS colour). It belongs to this expression.
        if self.i<node.end_byte:
            self.space(self.src[self.i:node.end_byte].decode("utf8"))
            self.i=node.end_byte
    def _visit(self,node,depth):
        if node.end_byte<=self.i:return
        typ=node.type
        if not node.child_count or "comment" in typ or typ in QUOTED and self.src[node.start_byte:node.start_byte+1] in (b'"',b"'") or typ=="template_string" and (b"$"+b"{") not in self.src[node.start_byte:node.end_byte]:
            self.consume(node.start_byte,node.end_byte,typ)
            return
        if typ=="ERROR":self.stats["recoveries"]+=1
        if depth>380:
            self.stats["deep"]+=1
            if node.start_byte>self.i:self.consume(self.i,node.start_byte,"")
            self.lex(self.src[max(self.i,node.start_byte):node.end_byte].decode("utf8"));self.i=node.end_byte
            return
        try_rewrite=typ in REWRITE and node.start_point.row==node.end_point.row and node.end_byte-node.start_byte<32768
        if not try_rewrite:
            for c in node.children:self.visit(c,depth+1)
            return
        if node.start_byte>self.i:
            self.space(self.src[self.i:node.start_byte].decode("utf8"));self.i=node.start_byte
        pos=len(self.ops);row=len(self.rows)
        kids=node.children;counts=[]
        for c in kids:
            old=len(self.ops)
            self.visit(c,depth+1)
            counts.append(len(self.ops)-old)
        if len(self.rows)==row:self.rewrite(typ,kids,pos,counts)
    def result(self):
        if self.i<len(self.src):self.space(self.src[self.i:].decode("utf8"))
        if self.raw or self.pending:self.flush("")
        mode=next(k for k,v in nu.EOL.items() if v==self.style)
        header="# @unit 1 "+self.target+" "+mode+" exact"+(" bom" if self.bom else "")+(" no-final" if self.noend else "")
        self.stats["lines"]=len(self.rows)
        return ("\n".join([header]+self.rows)+"\n").encode("utf8"),dict(self.stats)

def translate(data,target):
    tr=Translator(data,target)
    if target=="json" and len(data)>65536:
        tr.lex(tr.src.decode("utf8"),DATA);tr.i=len(tr.src);tr.stats["data"]=1
    elif tr.src:
        tree=parser(target).parse(tr.src)
        tr.stats["parser_warning"]=int(tree.root_node.has_error)
        tr.visit(tree.root_node)
    return tr.result()
