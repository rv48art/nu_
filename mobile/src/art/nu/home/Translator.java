// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;
import java.util.regex.*;
import java.nio.charset.StandardCharsets;
import java.util.zip.Deflater;
import static art.nu.home.Nu.valid;

/**
 * Adapter for Auku's installed Write.nu and Translate.nu programs.
 * This boundary only parses data and compiles nu_ source. It never evaluates
 * Python or JavaScript, imports a module, starts a process or opens a file.
 */
final class Translator {
    static final int NU=0,SYMBOLS=1,PY=2,JS=3;
    static final String[] NAMES={"nu_","nu_ symbols","Python 3","JavaScript"};
    static final String[] EXT={".nu",".nus",".py",".js"};
    static final int MAX=64000;
    final Nu n;
    final Machine emit,writer;
    final Map<String,Integer> topics=new HashMap<>();
    static final class Result {
        final String text,source;
        final byte[] code,packed;
        final boolean fallthrough;
        Result(String t,String s,byte[] b,boolean complex){
            text=t;source=s;code=b;packed=shrink(b);fallthrough=complex;
        }
    }
    static int bytes(String s){return s.getBytes(StandardCharsets.UTF_8).length;}
    static byte[] shrink(byte[] b){
        Deflater d=new Deflater(9);
        try{
            byte[] data=new byte[b.length+3];data[0]='N';data[1]='Z';data[2]='1';
            d.setInput(b);d.finish();int len=d.deflate(data,3,b.length)+3;
            return d.finished()&&len<b.length?Arrays.copyOf(data,len):b;
        }finally{d.end();}
    }
    Translator(Nu compiler,Machine generator,Machine w,String topicsSource){
        n=compiler;emit=generator;writer=w;
        // Geometry aliases can occur after command names in the token dictionary.
        String[] standard=("square hypot sum3 mean2 abs min2 max2 clamp distance2 text_equal array_sum dot2 distance3 "+
            "array_mean array_min array_max array_variance dot3 relu sigmoid cross3 normalize3 matmul transpose softmax "+
            "arc:relu-square arc:square-sqrt wave:sum3-relu wave:dot3-relu ring:mean-relu").split(" ");
        for(int i=0;i<standard.length;i++)n.canonical(256+i,standard[i]);
        for(String s:topicsSource.split("\\r?\\n"))if(s.startsWith("# @topic ")){
            String[] row=s.split(" +");
            for(int i=3;i<row.length;i++)topics.put(row[i],Integer.parseInt(row[2]));
        }
    }
    List<Object> examples(){return new ArrayList<>(writer.event(1));}
    String instructions(int mode){return (String)writer.event(mode).get(0);}
    // Parse two whole numbers only. Write.nu selects and emits the program.
    private static final String INT="(-?[0-9]{1,7})";
    // Command.Grammar may already have consumed "write", or "write code".
    // Match the remaining request and full input from the code editor alike.
    private static final String LANG="(?:nu_?|python3?|javascript|js|py|symbols?|glyphs?|nus)";
    private static final Pattern INTRO=Pattern.compile("^(?:please )?"+
        "(?:(?:write|make|create|generate|give|draft|build)(?: me)? )?"+
        "(?:(?:(?:some|a) )?(?:"+LANG+" )?(?:code|program|script)(?: in "+LANG+")? )?"+
        "(?:(?:to|for|that) )?(?:(?:print|prints|output|show|calculate|compute|display) )?(?:the )?");
    private static final Pattern[] PAIR={
        Pattern.compile("(?:add |sum of )"+INT+" and "+INT),
        Pattern.compile("subtract "+INT+" from "+INT),
        Pattern.compile("(?:multiply |product of )"+INT+" (?:by|and) "+INT),
        Pattern.compile("divide "+INT+" by "+INT)};
    private static final Pattern INFIX=Pattern.compile(INT+
        "(?:\\s*([+\\-*/×÷])\\s*| (plus|minus|times|multiplied by|divided by|over|x) )"+INT);
    static int[] arithmetic(String message){
        if(message.length()>512||message.indexOf('\n')>=0||message.indexOf('\r')>=0||
                message.indexOf(';')>=0||message.indexOf(0)>=0)return null;
        String s=INTRO.matcher(Command.plain(message).replace('−','-')).replaceFirst("");
        for(int i=0;i<PAIR.length;i++){
            Matcher m=PAIR[i].matcher(s);
            if(m.matches()){
                int a=Integer.parseInt(m.group(1)),b=Integer.parseInt(m.group(2));
                return i==1?new int[]{2,b,a}:new int[]{i+1,a,b};
            }
        }
        Matcher m=INFIX.matcher(s);
        if(!m.matches())return null;
        String word=m.group(2)==null?m.group(3):m.group(2);
        int op;
        switch(word){
            case "+":case "plus":op=1;break;
            case "-":case "minus":op=2;break;
            case "*":case "×":case "x":case "times":case "multiplied by":op=3;break;
            case "/":case "÷":case "over":case "divided by":op=4;break;
            default:return null;
        }
        return new int[]{op,Integer.parseInt(m.group(1)),Integer.parseInt(m.group(4))};
    }
    List<Object> draft(String request){return draft(request,-1);}
    List<Object> draft(String request,int selection){
        Object[] args=new Object[96];Arrays.fill(args,0);args[1]=-1;args[2]="";
        if(selection>=0){valid(selection<86,"Invalid example");args[10+selection]=1;}
        else{
            int[] pair=arithmetic(request);
            if(pair!=null)return new ArrayList<>(writer.event(5,pair[0],Integer.toString(pair[1]),
                    Integer.toString(pair[2]),pair[2]));
            String plain=Command.plain(request);
            for(String token:plain.split("[^a-z0-9]+")){
                Integer id=topics.get(token);if(id!=null)args[id]=1;
            }
            Matcher digits=Pattern.compile("(?<![\\p{L}\\d.])-?\\d+(?![.\\d]\\d)").matcher(plain);
            if(digits.find()){
                String val=digits.group();
                int q=val.length()<=7?Integer.parseInt(val):10000000;
                if(q<0)q=-2;
                args[1]=q;args[2]=Integer.toString(q);
            }
        }
        return new ArrayList<>(writer.event(args));
    }
    String out(int target,String op,String... args){
        valid(!Thread.currentThread().isInterrupted(),"Stopped.");
        Object[] input={target,op,"","","","","",""};
        for(int i=0;i<args.length;i++){
            valid(bytes(args[i])<=4096,"Split this expression into shorter assignments.");
            input[i+2]=args[i];
        }
        String v=(String)emit.event(input).get(0);
        valid(!v.equals("unsupported"),"Unsupported instruction "+op);
        return v;
    }
    Result convert(int from,int to,String input){
        valid(from>=0&&from<4&&to>=0&&to<4,"Choose two languages.");
        valid(input.length()<=MAX&&bytes(input)<=131072,"Keep the program below 64,000 characters.");
        valid(!input.trim().isEmpty(),"Enter a program first.");
        String source=input.replace("\r\n","\n").replace('\r','\n').replaceFirst("^\ufeff","");
        if(from>=PY)source=new ScriptReader(this,from==JS,source).convert();
        String nu=n.notation(n.notation(source,true),false);
        valid(nu.length()<=MAX,"The result is too long. Work on one function at a time.");
        byte[] code=n.compile(nu);
        if(to<2){
            String result=to==SYMBOLS?n.notation(nu,true):nu;
            valid(Arrays.equals(code,n.compile(result)),"The two notations disagree.");
            return new Result(result,nu,code,false);
        }
        Portable reverse=new Portable(this,nu,to==JS);
        String program=reverse.render();
        valid(program.length()<=MAX,"The result is too long. Work on one function at a time.");
        return new Result(program,nu,code,reverse.stackMode);
    }
    static String quote(String text){
        StringBuilder b=new StringBuilder("\"");
        for(int i=0;i<text.length();i++){
            char c=text.charAt(i);
            if(c=='\\'||c=='"')b.append('\\').append(c);
            else if(c=='\n')b.append("\\n");
            else if(c=='\r')b.append("\\r");
            else if(c=='\t')b.append("\\t");
            else if(c<32||c==0x2028||c==0x2029||c>=0x202a&&c<=0x202e||c>=0x2066&&c<=0x2069)
                b.append(String.format(Locale.ROOT,"\\u%04x",(int)c));
            else b.append(c);
        }
        return b.append('"').toString();
    }
}
