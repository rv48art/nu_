// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.util.*;
import java.util.regex.*;
import static art.nu.home.Nu.valid;

/** Bounded syntax adapter. Emits abstract operations for Translate.nu. */
final class ScriptReader {
    final Translator host;
    final boolean js;
    final List<Line> lines=new ArrayList<>();
    final Map<String,Function> functions=new LinkedHashMap<>();
    final Map<String,Variable> vars=new LinkedHashMap<>();
    final StringBuilder main=new StringBuilder(),procedures=new StringBuilder();
    StringBuilder dest=main;
    Line line;
    int at=0,pos=0,depth=0,sequence=0,slots=0,operations=0;
    Function defining;
    boolean math;
    static final int ANY=0,NUMBER=1,TEXT=2,LIST=3,LOGIC=4;
    static final String[] LONG={"!==","===","**","<=",">=","==","!=","+=","-=","*=","/=","++","--","//","%="};
    static final Pattern NAME=Pattern.compile("[A-Za-z_][A-Za-z_0-9]{0,47}");
    static final Pattern NUMBER_TOKEN=Pattern.compile("(?:[0-9]+(?:\\.[0-9]*)?|\\.[0-9]+)(?:[eE][+-]?[0-9]+)?");
    static final Set<String> RESERVED=new HashSet<>(Arrays.asList(("for while else if in def class lambda return try except finally with as yield import from assert and or break continue global nonlocal raise pass async await is not None True False let var const function catch throw do this new switch case delete typeof null true false undefined eval super export default debugger void of instanceof").split(" ")));
    static final class Line {
        final int level,row;
        final List<String> tokens;
        final boolean braces;
        Line(int l,int no,List<String> t,boolean block){level=l;row=no;tokens=t;braces=block;}
    }
    static final class Variable {
        final int index;
        int kind;
        final boolean fixed;
        Variable(int n,int type,boolean constant){index=n;kind=type;fixed=constant;}
    }
    static final class Function {
        String id;
        int count,kind=ANY;
        boolean done;
    }
    ScriptReader(Translator h,boolean script,String source){
        host=h;js=script;tokenize(source);
    }
    static void check(boolean ok,int row,String why){
        if(!ok)throw new IllegalArgumentException("Line "+row+" · "+why);
    }
    void require(boolean ok,String message){check(ok,line.row,message);}
    void tokenize(String source){
        int level=0,parens=0,tokenCount=0,row=0,start=0,pad=0;
        List<String> tokens=new ArrayList<>();
        for(String raw:source.split("\n",-1)){
            row++;
            check(row<=4096,row,"Split this file into smaller examples.");
            int i=0;
            while(i<raw.length()&&raw.charAt(i)==' ')i++;
            if(!js&&i<raw.length())check(raw.charAt(i)!='\t',row,"Use spaces for indentation.");
            if(tokens.isEmpty()){pad=i;start=row;}
            while(i<raw.length()){
                char c=raw.charAt(i);
                if(c==' '||c=='\t'){i++;continue;}
                if(js?raw.startsWith("//",i):c=='#')break;
                if(js&&parens==0&&(c=='{'||c=='}'||c==';')){
                    if(!tokens.isEmpty()){
                        lines.add(new Line(level,start,tokens,c=='{'));
                        tokens=new ArrayList<>();start=row;
                    }else check(c!='{',row,"Use braces only after a condition or function header.");
                    if(c=='{')level++;
                    if(c=='}')level--;
                    check(level>=0&&level<=24,row,"Check the braces and nesting.");
                    i++;continue;
                }
                check(++tokenCount<=16000,row,"Split this file into smaller examples.");
                if(c=='"'||c=='\''){
                    StringBuilder quoted=new StringBuilder("\"");
                    int j=i+1;
                    boolean end=false;
                    while(j<raw.length()){
                        char q=raw.charAt(j++);
                        if(q==c){end=true;break;}
                        if(q=='\\'){
                            check(j<raw.length(),row,"Incomplete string escape.");
                            char e=raw.charAt(j++);
                            if(e=='\'')quoted.append('\'');
                            else{
                                check(e!='/'||js,row,"Unsupported Python escape.");
                                quoted.append('\\').append(e);
                            }
                        }else if(q=='"')quoted.append("\\\"");
                        else quoted.append(q);
                    }
                    check(end,row,"Close the quoted string.");
                    try{tokens.add(Translator.quote((String)Nu.literal(quoted.append('"').toString())));}
                    catch(RuntimeException e){check(false,row,"Use simple strings with standard escapes.");}
                    i=j;continue;
                }
                if(Character.isDigit(c)||c=='.'&&i+1<raw.length()&&Character.isDigit(raw.charAt(i+1))){
                    Matcher number=NUMBER_TOKEN.matcher(raw).region(i,raw.length());
                    check(number.lookingAt(),row,"Invalid number.");
                    String v=number.group();
                    if(v.startsWith("."))v="0"+v;
                    if(v.endsWith("."))v+="0";
                    check(v.length()<96&&!v.matches("0[0-9].*"),row,"Use a decimal number without leading zeros.");
                    tokens.add(v);i=number.end();continue;
                }
                if(c>='a'&&c<='z'||c>='A'&&c<='Z'||c=='_'){
                    int j=i+1;
                    while(j<raw.length()){
                        char e=raw.charAt(j);
                        if(e>='a'&&e<='z'||e>='A'&&e<='Z'||e=='_'||e>='0'&&e<='9')j++;else break;
                    }
                    check(j-i<=48,row,"Shorten the variable name.");
                    tokens.add(raw.substring(i,j));i=j;continue;
                }
                if(c=='('||c=='[')parens++;
                if(c==')'||c==']')parens--;
                check(parens>=0&&parens<=32,row,"Check parentheses and brackets.");
                String token=null;
                for(String op:LONG)if(raw.startsWith(op,i)){token=op;break;}
                if(token==null){
                    check((js&&c==';')||"()+-*/%:<>=,.[]!".indexOf(c)>=0,row,"Unsupported token. Use simple expressions and blocks.");
                    token=String.valueOf(c);
                }
                tokens.add(token);i+=token.length();
            }
            if(parens==0&&!tokens.isEmpty()){
                lines.add(new Line(js?level:pad,start,tokens,false));tokens=new ArrayList<>();
            }
        }
        check(parens==0&&level==0,row,"Close the open block or expression.");
        valid(!lines.isEmpty(),"Enter a program.");
    }
    String convert(){
        check(lines.get(0).level==0,lines.get(0).row,"Start the first statement at the left margin.");
        block(0,0,null);
        require(at==lines.size(),"Check indentation.");
        emit("halt");
        main.append(procedures);
        return main.toString();
    }
    void emit(String opcode,Object... args){
        require(++operations<=12000&&main.length()+procedures.length()<Translator.MAX,"Split this file into smaller programs.");
        String[] parts=new String[args.length];
        for(int i=0;i<args.length;i++)parts[i]=args[i].toString();
        try{dest.append(host.out(0,opcode,parts)).append('\n');}
        catch(IllegalArgumentException ex){require(false,ex.getMessage());}
    }
    int next(){return ++sequence;}
    int slot(){require(slots<4096,"Too many variables.");return slots++;}
    String get(int i){return i>=0&&i<line.tokens.size()?line.tokens.get(i):"";}
    String peek(){return get(pos);}
    boolean eat(String t){if(t.equals(peek())){pos++;return true;}return false;}
    void want(String s){require(eat(s),"Expected “"+s+"”.");}
    String take(){require(pos<line.tokens.size(),"Missing expression.");return line.tokens.get(pos++);}
    String name(){
        String s=take();require(NAME.matcher(s).matches()&&!RESERVED.contains(s),"Expected a variable name.");return s;
    }
    void end(){
        require(pos==line.tokens.size(),"Unsupported syntax at “"+peek()+"”.");
        require(!line.braces,"This statement cannot open a block.");
    }
    void header(){
        if(js)require(line.braces,"Open the block with { on this line.");
        else want(":");
        require(pos==line.tokens.size(),"Use a new line for the body.");
    }
    void child(int nesting,Integer loop){
        int parent=line.level;
        require(at<lines.size()&&lines.get(at).level>parent,"Add a block of statements.");
        block(lines.get(at).level,nesting+1,loop);
    }
    void block(int level,int nesting,Integer loop){
        check(nesting<=24,lines.get(at).row,"Keep blocks below 24 levels.");
        while(at<lines.size()){
            Line upcoming=lines.get(at);
            if(upcoming.level<level)break;
            line=upcoming;pos=0;at++;
            require(line.level==level,"Check indentation.");
            if(defining!=null)require(!defining.done,"Put the return at the end of the function.");
            if(!js&&eat("import")){
                require(level==0&&eat("math"),"Only import math is supported.");math=true;end();
            }else if(eat(js?"function":"def")){
                require(level==0&&defining==null,"Define functions at the top level.");
                String fn=name();require(!functions.containsKey(fn)&&!vars.containsKey(fn),"Repeated function name.");
                Function f=new Function();f.id="f"+next();functions.put(fn,f);
                want("(");
                List<String> args=new ArrayList<>();
                if(!eat(")")){
                    do{
                        String arg=name();require(!args.contains(arg)&&args.size()<16,"Use up to 16 different arguments.");
                        args.add(arg);
                    }while(eat(","));
                    want(")");
                }
                header();f.count=args.size();
                LinkedHashMap<String,Variable> saved=new LinkedHashMap<>(vars);int old=slots;
                slots=0;vars.clear();dest=procedures;defining=f;emit("func",f.id);
                for(String arg:args)vars.put(arg,new Variable(slot(),ANY,false));
                for(int i=args.size()-1;i>=0;i--)emit("assign",i);
                child(nesting,null);
                require(f.done,"End the function with return and one expression.");
                dest=main;defining=null;vars.clear();vars.putAll(saved);slots=old;
            }else if(eat("return")){
                require(defining!=null&&nesting==1,"Use one final return in a function.");
                defining.kind=expression();end();emit("result");defining.done=true;
            }else if(eat("if")){
                int id=next();
                if(js)want("(");int kind=expression();if(js)want(")");
                require(!js||kind!=LIST,"Use a numeric test.");
                header();emit("branch",id);
                child(nesting,loop);
                if(at<lines.size()&&lines.get(at).level==level&&lines.get(at).tokens.get(0).equals("else")){
                    line=lines.get(at++);pos=1;header();
                    emit("elseBranch",id);child(nesting,loop);emit("elseEnd",id);
                }else emit("endIf",id);
            }else if(eat("while")){
                int id=next();emit("loop",id);
                if(js)want("(");int kind=expression();if(js)want(")");
                require(!js||kind!=LIST,"Use a numeric test.");
                header();emit("check",id);child(nesting,id);emit("repeat",id);
            }else if(eat("for")){
                if(js)jsFor(nesting);else range(nesting);
            }else if(eat("break")){
                require(loop!=null,"Break needs a loop.");end();emit("leave",loop);
            }else if(!js&&eat("pass"))end();
            else if(!js&&peek().equals("print")&&get(pos+1).equals("(")||js&&peek().equals("console")&&get(pos+1).equals(".")){
                if(js){want("console");want(".");want("log");}else want("print");
                want("(");int kind=expression();require(kind!=LIST,"Print one element at a time.");
                require(!peek().equals(","),"Print one expression per line.");want(")");end();
                if(kind==LOGIC){
                    int id=next();emit("branch",id);emit("literal",js?"\"true\"":"\"True\"");emit("elseBranch",id);
                    emit("literal",js?"\"false\"":"\"False\"");emit("elseEnd",id);
                }
                emit("output");
            }else{
                assignment(false);end();
            }
        }
    }
    Variable read(String name){
        Variable v=vars.get(name);require(v!=null,"Define "+name+" before using it. Functions use local arguments.");return v;
    }
    void range(int nesting){
        String key=name();want("in");want("range");want("(");
        int start=slot(),end=slot();
        numeric(expression());int increment=1;
        if(eat(",")){
            emit("assign",start);numeric(expression());emit("assign",end);
            if(eat(",")){
                boolean minus=eat("-");String v=take();require(v.matches("[1-9][0-9]{0,6}"),"Use a nonzero whole-number step.");
                increment=Integer.parseInt(v)*(minus?-1:1);
            }
        }else{
            emit("assign",end);emit("range",start,0);
        }
        want(")");header();
        Variable v=vars.get(key);
        if(v==null){v=new Variable(slot(),NUMBER,false);vars.put(key,v);}
        v.kind=NUMBER;
        int id=next();emit("loop",id);emit("condition",start,end,increment<0?"gt":"lt",id);
        emit("variable",start);emit("assign",v.index);
        child(nesting,id);emit("increment",start,increment);emit("repeat",id);
    }
    void jsFor(int nesting){
        int id=next();want("(");
        boolean scoped=peek().equals("let");String counter=get(pos+(scoped||peek().equals("var")?1:0));
        assignment(false);want(";");emit("loop",id);numeric(expression());want(";");emit("check",id);
        StringBuilder saved=dest;dest=new StringBuilder();
        assignment(true);String inc=dest.toString();dest=saved;want(")");header();
        child(nesting,id);dest.append(inc);emit("repeat",id);
        if(scoped)vars.remove(counter);
    }
    void assignment(boolean update){
        boolean fixed=js&&eat("const"),declaration=js&&(fixed||eat("let")||eat("var"));
        if(update)require(!declaration,"Use an update expression in the final for clause.");
        boolean before=js&&(peek().equals("++")||peek().equals("--"));
        String prefix=before?take():"";
        String key=name();
        require(!functions.containsKey(key),"Do not shadow a function.");
        Variable v=vars.get(key);
        if(declaration)require(v==null,"This name is already in scope.");
        if(eat("[")){
            require(!before&&!declaration&&v!=null&&(v.kind==LIST||v.kind==ANY),"Use an existing list.");
            emit("variable",v.index);numeric(expression());want("]");want("=");int type=expression();
            require(type!=LIST,"Use a scalar list item.");emit("update");return;
        }
        require(v==null||!v.fixed,"Cannot change a const variable.");
        if(js&&!declaration&&v==null)require(false,"Declare the variable with let or const.");
        if(js&&(before||peek().equals("++")||peek().equals("--"))){
            require(v!=null,"Increment an existing variable.");
            String op=before?prefix:take();numeric(v.kind);
            emit("increment",v.index,op.equals("++")?1:-1);return;
        }
        String op=take();
        require(op.matches("[+*/%-]?="),"Expected an assignment, print or supported block.");
        if(!op.equals("=")){
            require(v!=null&& !declaration,"Assign the initial value first.");emit("variable",v.index);
        }
        int type=expression();
        if(!op.equals("="))type=binary(op.substring(0,1),v.kind,type);
        if(v==null){v=new Variable(slot(),type,fixed);vars.put(key,v);}
        v.kind=type;emit("assign",v.index);
    }
    void numeric(int kind){require(kind!=TEXT&&kind!=LIST,"Use numbers in this expression.");}
    int binary(String op,int lhs,int rhs){
        if(op.equals("+")&&(lhs==TEXT||rhs==TEXT)){
            require((lhs==TEXT||lhs==ANY)&&(rhs==TEXT||rhs==ANY),"Join two strings or add two numbers.");
            emit("+");return TEXT;
        }
        if(lhs==TEXT||rhs==TEXT){
            require((lhs==TEXT||lhs==ANY)&&(rhs==TEXT||rhs==ANY)&&
                (op.equals("==")||op.equals("===")||op.equals("!=")||op.equals("!==")),"Only string equality and concatenation are supported.");
            emit(op.startsWith("!")?"different":"same");return LOGIC;
        }
        numeric(lhs);numeric(rhs);
        if(op.equals("%")&&js)emit("jsRem",slot(),slot(),next());
        else emit(op);
        return rank(op)==1?LOGIC:NUMBER;
    }
    int rank(String x){
        if(x.equals("<")||x.equals(">")||x.equals("<=")||x.equals(">=")||x.equals("==")||x.equals("!=")||
            js&&(x.equals("===")||x.equals("!==")))return 1;
        if(x.equals("+")||x.equals("-"))return 2;
        if(x.equals("*")||x.equals("/")||x.equals("%")||!js&&x.equals("//"))return 3;
        return 0;
    }
    int expression(){return expr(1);}
    int expr(int level){
        require(++depth<=40,"Split this expression into smaller assignments.");
        int left=atom();boolean compared=false;
        while(rank(peek())>=level){
            String op=take();int p=rank(op);
            require(!compared||p!=1,"Use separate comparisons.");
            int rhs=expr(p+1);left=binary(op,left,rhs);compared=p==1;
        }
        depth--;return left;
    }
    int atom(){
        int k;
        if(eat("-")){k=expr(4);numeric(k);emit("negative");return NUMBER;}
        if(eat("+")){k=expr(4);numeric(k);return NUMBER;}
        if(js?eat("!"):eat("not")){k=expr(js?4:1);numeric(k);emit("boolNot");return LOGIC;}
        if(eat("(")){k=expression();want(")");}
        else if(eat("[")){
            int length=0;
            if(!eat("]")){
                do{expression();length++;}while(eat(",")&&!peek().equals("]"));
                want("]");
            }
            require(length<=4096,"Use at most 4,096 items.");emit("list",length);k=LIST;
        }else if(peek().startsWith("\"")){emit("literal",take());k=TEXT;}
        else if(NUMBER_TOKEN.matcher(peek()).matches()){
            String value=take();
            if(js)try{valid(Math.abs(Double.parseDouble(value))<=9007199254740991D,"Use safe integers.");}
            catch(IllegalArgumentException ex){require(false,"Use numbers in JavaScript’s safe range.");}
            emit("literal",value);k=NUMBER;
        }else if(eat(js?"true":"True")){emit("literal","1");k=LOGIC;}
        else if(eat(js?"false":"False")){emit("literal","0");k=LOGIC;}
        else{
            String key=name();
            if(key.equals(js?"Math":"math")&&eat(".")){
                require(js||math,"Use import math before math functions.");
                String fn=name();
                if(fn.equals(js?"PI":"pi")){emit("literal","3.141592653589793");k=NUMBER;}
                else k=call(fn,true);
            }else if(peek().equals("("))k=call(key,false);
            else{Variable v=read(key);emit("variable",v.index);k=v.kind;}
        }
        while(true){
            if(eat("[")){
                require(k==LIST||k==TEXT||k==ANY,"Index a string or list.");
                numeric(expression());want("]");emit("element");k=k==TEXT?TEXT:ANY;
            }else if(js&&eat(".")){
                want("length");require(k==LIST||k==ANY,"Use .length on a list. Text length uses different Unicode units.");emit("size");k=NUMBER;
            }else break;
        }
        if(eat("**")){numeric(k);require(eat("2")&&!peek().equals("**"),"Only squares with exponent 2 are supported.");emit("pow2");k=NUMBER;}
        return k;
    }
    int call(String key,boolean mathMethod){
        Function fn=mathMethod?null:functions.get(key);
        if(fn==null){
            boolean allowed=mathMethod?(js?"abs min max sqrt sin cos hypot floor":"sqrt sin cos hypot floor").contains(key):
                js?key.equals("Number"):Arrays.asList("abs","min","max","sum","len","int").contains(key);
            require(allowed,"Unsupported function “"+key+"”. Use a local function or simple arithmetic.");
        }
        want("(");int count=0,first=ANY;
        if(!eat(")")){
            do{
                int k=expression();if(count==0)first=k;
                if(count>0&&fn==null)numeric(k);
                count++;
            }while(eat(","));
            want(")");
        }
        if(fn!=null){
            require(count==fn.count&&fn.done,"Use a previously defined, nonrecursive function with matching arguments.");
            emit("invoke",fn.id);return fn.kind;
        }
        if(key.equals("len")||key.equals("sum")||!js&&(key.equals("min")||key.equals("max"))&&count==1){
            require(count==1&&(first==LIST||first==ANY||first==TEXT&&key.equals("len")),"Supply one list.");
            emit(key.equals("len")?"size":key.equals("sum")?"sum":key+"Value");
            return NUMBER;
        }
        if(key.equals("int")||key.equals("Number")){
            require(first==LOGIC&&count==1,"Only int(comparison) is supported.");return NUMBER;
        }
        require(Arrays.asList("abs","min","max","sqrt","sin","cos","hypot","floor").contains(key),"Unsupported math function.");
        numeric(first);
        require(count==((key.equals("min")||key.equals("max")||key.equals("hypot"))?2:1),"Check the number of arguments.");
        emit(key.equals("floor")?"roundDown":key);return NUMBER;
    }
}
