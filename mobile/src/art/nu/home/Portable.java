// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.util.*;
import static art.nu.home.Nu.valid;

/**
 * Builds structured expressions for ordinary nu_ programs. If a jump enters
 * the middle of an expression or a call needs a private frame, ask Translate.nu
 * for standalone code with an explicit data stack and program counter.
 */
final class Portable {
    private static final String[] HELPERS={"nuTruth","nuMod","nuVariance","nuSigmoid","nuNormalize","nuCross","nuSoftmax","nuMatMul"};
    private final Translator host;
    private final boolean js;
    private final List<Op> rows=new ArrayList<>();
    private final Map<String,Integer> labels=new HashMap<>();
    private final StringBuilder code=new StringBuilder();
    private final Set<String> names=new LinkedHashSet<>();
    private final Set<String> outer=new LinkedHashSet<>();
    private int temp=0;
    boolean stackMode;
    static final class Op {
        final String op,arg;
        final int line;
        int target=-1;
        Op(String cmd,String v,int n){op=cmd;arg=v;line=n;}
        int count(){return Integer.parseInt(arg);}
    }
    static final class LowLevel extends RuntimeException {}
    static void structure(boolean condition){if(!condition)throw new LowLevel();}
    Portable(Translator bridge,String source,boolean javascript){
        host=bridge;js=javascript;
        int number=0;
        for(String raw:source.split("\n")){
            number++;
            String line=raw.trim();
            if(line.isEmpty()||line.startsWith("#"))continue;
            if(line.endsWith(":")&&line.matches("[A-Za-z_]\\w*:")){
                labels.put(line.substring(0,line.length()-1),rows.size());
                continue;
            }
            String[] parts=line.split("\\s+",2);
            String key=parts[0],value=parts.length==2?parts[1]:"";
            if(key.equals("push")){
                Object v=Nu.literal(value);
                if(js&&v instanceof Long)
                    valid(Math.abs((long)v)<=9007199254740991L,"Line "+number+" · This integer exceeds JavaScript’s exact range. Use Python.");
                value=v instanceof String?Translator.quote((String)v):v.toString();
                if(value.startsWith("-"))value="("+value+")";
            }else if(key.equals("store")||key.equals("load")||key.equals("array"))value=Integer.toString(Integer.parseInt(value));
            switch(key){
                case "arc:relu-square":compound("relu","square",number);break;
                case "arc:square-sqrt":compound("square","sqrt",number);break;
                case "wave:sum3-relu":compound("sum3","relu",number);break;
                case "wave:dot3-relu":compound("dot3","relu",number);break;
                case "ring:mean-relu":compound("array_mean","relu",number);break;
                default:rows.add(new Op(key,value,number));
            }
        }
        for(int i=0;i<rows.size();i++){
            Op r=rows.get(i);
            if(r.op.equals("jump")||r.op.equals("jz")||r.op.equals("call")){
                Integer target=labels.get(r.arg);valid(target!=null,"Missing branch label.");
                r.target=target;
            }
        }
    }
    void compound(String a,String b,int row){
        rows.add(new Op(a,"",row));rows.add(new Op(b,"",row));
    }
    int arity(String op){
        switch(op){
            case "sin":case "cos":case "sqrt":case "square":case "abs":case "len":case "relu":case "sigmoid":
            case "array_sum":case "array_mean":case "array_min":case "array_max":case "array_variance":
            case "transpose":case "softmax":case "normalize3":return 1;
            case "sum3":case "clamp":case "setindex":return 3;
            case "dot2":case "distance2":return 4;
            case "dot3":case "distance3":return 6;
            default:return 2;
        }
    }
    String out(String key,String... values){return host.out(js?2:1,key,values);}
    void line(int depth,String value){
        if(value.isEmpty())return;
        valid(depth<=32&&code.length()<Translator.MAX,"Split this program into smaller parts.");
        for(String v:value.split("\n",-1)){
            for(int j=0;j<depth;j++)code.append("    ");
            code.append(v).append('\n');
        }
    }
    String render(){
        try{
            int last=rows.size();
            if(last>0&&rows.get(last-1).op.equals("halt"))last--;
            structured(0,last,0);
            if(code.length()==0)line(0,js?"// No output":"# No output");
        }catch(LowLevel e){
            code.setLength(0);stackMode=true;blocks();
        }
        String text=code.toString();StringBuilder prefix=new StringBuilder();
        for(String key:HELPERS)if(text.contains(key+"(")){
            String helper=out(key);
            if(!helper.isEmpty())prefix.append(helper).append("\n\n");
        }
        if(js&&!stackMode)for(String key:outer)prefix.append(out("declare",key,"0")).append('\n');
        String full=prefix.append(text).toString();
        if(!js&&full.contains("math."))full="import math\n\n"+full;
        return full;
    }
    String[] take(ArrayList<String> stack,int count){
        int n=stack.size()-count;structure(n>=0);
        List<String> tail=stack.subList(n,stack.size());String[] args=tail.toArray(new String[0]);tail.clear();return args;
    }
    String pop(ArrayList<String> stack){structure(!stack.isEmpty());return stack.remove(stack.size()-1);}
    String expression(String op,String[] args){
        for(String x:args)structure(x.length()<420);
        String result=out(op,args);
        structure(result.length()<420);return result;
    }
    void structured(int from,int end,int level){
        structure(level<=24&&from<=end);
        ArrayList<String> stack=new ArrayList<>();
        int count=code.length(),exprStart=from;
        for(int i=from;i<end;i++){
            Op r=rows.get(i);
            if(stack.isEmpty())exprStart=i;
            switch(r.op){
                case "push":stack.add(r.arg);break;
                case "load":
                    structure(names.contains("v"+r.arg));stack.add("v"+r.arg);break;
                case "store":{
                    String expr=pop(stack),key="v"+r.arg;
                    structure(stack.isEmpty());
                    boolean first=names.add(key);
                    if(js&&first&&level>0){outer.add(key);first=false;}
                    line(level,out(first?"declare":"store",key,expr));break;
                }
                case "array":{
                    String items=String.join(", ",take(stack,r.count()));
                    structure(items.length()<=400);
                    stack.add(expression("list",new String[]{items}));break;
                }
                case "setindex":{
                    String[] args=take(stack,3);structure(stack.isEmpty()&&args[0].matches("v[0-9]+"));
                    line(level,out(r.op,args));break;
                }
                case "print":{
                    String v=pop(stack);structure(stack.isEmpty());line(level,out("print",v));break;
                }
                case "jz":{
                    String test=pop(stack);structure(stack.isEmpty()&&r.target>i&&r.target<=end);
                    if(test.startsWith(js?"Number(":"int(")&&test.endsWith(")"))test=test.substring(js?6:3);
                    int other=r.target;Op preceding=rows.get(other-1);
                    if(preceding.op.equals("jump")&&preceding.target==exprStart){
                        String cond=js&&test.startsWith("[")?"nuTruth("+test+")":test;
                        line(level,out("while",cond));structured(i+1,other-1,level+1);
                        line(level,out("end"));i=other-1;
                    }else if(preceding.op.equals("jump")&&preceding.target>=other&&preceding.target<=end){
                        line(level,out("if",test));structured(i+1,other-1,level+1);line(level,out("else"));
                        structured(other,preceding.target,level+1);line(level,out("end"));i=preceding.target-1;
                    }else{
                        line(level,out("if",test));structured(i+1,other,level+1);
                        line(level,out("end"));i=other-1;
                    }
                    break;
                }
                case "halt":case "jump":case "call":case "ret":case "pop":throw new LowLevel();
                default:stack.add(expression(r.op,take(stack,arity(r.op))));
            }
        }
        structure(stack.isEmpty());
        if(!js&&level>0&&count==code.length())line(level,"pass");
    }
    void blocks(){
        int size=rows.size();
        TreeSet<Integer> starts=new TreeSet<>();starts.add(0);starts.add(size);
        for(int i=0;i<size;i++){
            Op op=rows.get(i);
            if(op.target>=0)starts.add(op.target);
            if(op.target>=0||op.op.equals("ret")||op.op.equals("halt"))starts.add(i+1);
        }
        line(0,out("preamble"));
        for(int start:starts){
            if(start==size)break;
            int end=starts.higher(start);
            line(1,out("block",String.valueOf(start)));boolean finish=false;
            for(int pc=start;pc<end;pc++){
                Op r=rows.get(pc);String addr=String.valueOf(r.target),next=String.valueOf(pc+1);
                switch(r.op){
                    case "push":line(2,out("push",r.arg));break;
                    case "load":line(2,out("push","mem["+r.arg+"]"));break;
                    case "store":line(2,out("assign",r.arg));break;
                    case "array":line(2,r.count()==0?out("push","[]"):out("take",r.arg));break;
                    case "pop":line(2,out("drop"));break;
                    case "print":line(2,out("print","s.pop()"));break;
                    case "jump":line(2,out("branch",addr));finish=true;break;
                    case "jz":line(2,out("jz",next,addr));finish=true;break;
                    case "call":line(2,out("invoke",next,addr));finish=true;break;
                    case "ret":line(2,out("return"));finish=true;break;
                    case "halt":line(2,out("halt"));finish=true;break;
                    default:{
                        String[] args=new String[arity(r.op)];
                        for(int j=args.length-1;j>=0;j--){
                            args[j]="t"+(++temp);line(2,out("pop",args[j]));
                        }
                        String result=out(r.op,args);
                        line(2,r.op.equals("setindex")?result:out("push",result));
                    }
                }
            }
            if(!finish)line(2,out("branch",String.valueOf(end)));
            line(1,out("end"));
        }
        line(0,out("postamble"));
    }
}
