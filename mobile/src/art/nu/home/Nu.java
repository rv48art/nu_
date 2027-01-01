// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;

import java.io.*;
import java.util.*;
import java.nio.*;
import java.nio.charset.*;
import java.util.regex.*;
import java.util.zip.*;

/** The scalar, vector and matrix nu_ language. No host calls are part of the VM. */
public final class Nu {
    private static final int LIMIT = 1048576;
    private static final Charset UTF = StandardCharsets.UTF_8;
    private static final Pattern NAME = Pattern.compile("[A-Za-z_][A-Za-z0-9_]{0,62}");
    private static final Pattern NUM = Pattern.compile("-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?(?:[eE][+-]?[0-9]+)?");
    private static final Pattern TOKEN = Pattern.compile("(?m)^([ \\t]*)([^ \\t\\r\\n]+)");
    static final int[][] PAIRS = {{146,128},{128,25},{130,146},{145,146},{141,146}};
    private final Map<String,Integer> tokens = new HashMap<>();
    private final Map<Integer,String> names = new HashMap<>();

    public Nu(InputStream input) throws IOException {
        try (BufferedReader r=new BufferedReader(new InputStreamReader(input,UTF))) {
            for(String s;(s=r.readLine())!=null;) {
                int i=s.lastIndexOf('\t');
                valid(i>0,"Invalid language catalog");
                int id=Integer.parseInt(s.substring(i+1));
                String word=s.substring(0,i);
                tokens.put(word,id);
                if (word.matches("[a-z][a-z0-9_:.-]*") && !word.startsWith("geo:"))
                    names.put(id,word);
            }
        }
        names.put(1,"push");
        valid(names.size()==59,"Incomplete token table");
    }
    public void canonical(int id,String name) {
        valid(Integer.valueOf(id).equals(tokens.get(name)),"Unknown command");
        names.put(id,id==1?"push":name);
    }
    public String notation(String text,boolean glyphs) {
        valid(text.length()<=LIMIT*2,"Source is too large");
        Matcher m=TOKEN.matcher(text);
        StringBuffer result=new StringBuffer();
        while(m.find()){
            String word=m.group(2);
            Integer id=tokens.get(word);
            if(id==null) continue;
            String value=glyphs?String.valueOf((char)(0xe000+id)):
                (word.length()==1 && word.charAt(0)>=0xe000 ? names.get(id):word);
            m.appendReplacement(result,Matcher.quoteReplacement(m.group(1)+value));
        }
        return m.appendTail(result).toString();
    }
    static void valid(boolean flag, String reason) {
        if(!flag)throw new IllegalArgumentException(reason);
    }
    static boolean branch(int op){return op>=12 && op<=14;}
    static boolean arg(int op){return (op>=1&&op<=3)||op==16||branch(op);}
    static int opcode(int id){return id>255?id-128:id;}
    private static boolean utf(String s){
        return s.indexOf(0)<0 && UTF.newEncoder().canEncode(s);
    }
    private static String quoted(String value) {
        int n=value.length();
        valid(n>1 && value.charAt(0)=='"' && value.charAt(n-1)=='"',"Expected a quoted string");
        StringBuilder s=new StringBuilder();
        for(int p=1;p<n-1;p++){
            char c=value.charAt(p);
            valid(c>=32 && c!='"',"Invalid JSON string");
            if(c!='\\'){s.append(c);continue;}
            valid(++p<n-1,"Bad escape");
            c=value.charAt(p);
            int i="\"\\/bfnrt".indexOf(c);
            if(i>=0)s.append("\"\\/\b\f\n\r\t".charAt(i));
            else{
                valid(c=='u' && p+4<n-1,"Bad Unicode escape");
                String h=value.substring(p+1,p+5);
                valid(h.matches("[0-9A-Fa-f]{4}"),"Bad Unicode escape");
                s.append((char)Integer.parseInt(h,16));p+=4;
            }
        }
        String v=s.toString();
        valid(v.getBytes(UTF).length<=4096 && utf(v),"Invalid or long text");
        return v;
    }
    static Object literal(String v) {
        if(v.startsWith("\""))return quoted(v);
        valid(v.length()<=128 && NUM.matcher(v).matches(),"Use a number or a quoted string");
        if(v.contains(".")||v.contains("e")||v.contains("E")){
            double d=Double.parseDouble(v);valid(Double.isFinite(d),"Non-finite number");return d;
        }
        long l=Long.parseLong(v);valid(l!=Long.MIN_VALUE,"Integer outside language range");return l;
    }
    static final class Row {
        int op,value;
        String jump;
        int line;
        Row(int op,int at){this.op=op;line=at;}
    }
    public byte[] compile(String text){return compile(text,Collections.<String,String>emptyMap());}
    public byte[] compile(String text,Map<String,String> input) {
        valid(text.length()<=2*LIMIT && text.getBytes(UTF).length<=2*LIMIT,"Source too large");
        List<Row> rows=new ArrayList<>();
        Map<String,Integer> labels=new HashMap<>();
        Map<Object,Integer> constants=new LinkedHashMap<>();
        Set<String> seen=new HashSet<>();
        Map<String,Integer> slots=new HashMap<>();
        boolean[] used=new boolean[4096];
        Map<String,String> supplied=new HashMap<>(input);
        String bind=null;
        int at=0;
        try(BufferedReader reader=new BufferedReader(new StringReader(text))){
            for(String line;(line=reader.readLine())!=null;){
                ++at;
                valid(at<=131072,"Too many lines");
                String s=line.trim();
                if(s.startsWith("# @slot ")){
                    String[] parts=s.split(" ",-1);
                    valid(parts.length==4 && NAME.matcher(parts[2]).matches() &&
                          parts[3].matches("[0-9]{1,4}"),"Expected # @slot name 0..4095");
                    int address=Integer.parseInt(parts[3]);
                    valid(address<4096 && !used[address] && !slots.containsKey(parts[2]),"Invalid or repeated slot");
                    slots.put(parts[2],address);used[address]=true;continue;
                }
                if(s.startsWith("# @input ")){
                    String name=s.substring(9);
                    valid(bind==null && NAME.matcher(name).matches() && seen.add(name),"Invalid or repeated input");
                    bind=name;
                    continue;
                }
                if(s.isEmpty()||s.startsWith("#"))continue;
                if(s.endsWith(":") && s.matches("[A-Za-z_]\\w*:")){
                    valid(bind==null,"Input must precede push");
                    valid(labels.put(s.substring(0,s.length()-1),rows.size())==null,"Duplicate label");
                    continue;
                }
                String[] fields=s.split("\\s+",2);
                Integer id=tokens.get(fields[0]);
                valid(id!=null,"Unknown command");
                int op=opcode(id);
                valid(bind==null || op==1,"Expected push after input");
                valid(arg(op)==(fields.length==2),"Wrong number of operands");
                valid(rows.size()<65536,"Too many instructions");
                Row row=new Row(op,at);
                if(op==1){
                    Object v=literal(fields[1]);
                    if(bind!=null){
                        String custom=supplied.remove(bind);
                        if(custom!=null){
                            Object arg=v instanceof String && !custom.startsWith("\"")?custom:literal(custom);
                            valid(arg.getClass()==v.getClass(),"Input type mismatch");
                            if(arg instanceof String)valid(utf(custom)&&custom.getBytes(UTF).length<=4096,"Invalid input");
                            v=arg;
                        }
                        bind=null;
                    }
                    if(!constants.containsKey(v))constants.put(v,constants.size());
                    valid(constants.size()<=4096,"Constant pool full");
                    row.value=constants.get(v);
                } else if(branch(op)){
                    row.jump=fields[1];
                } else if(arg(op)){
                    if((op==2 || op==3) && fields[1].startsWith("@")){
                        Integer address=slots.get(fields[1].substring(1));
                        valid(address!=null,"Unknown slot");row.value=address;
                    }else row.value=Integer.parseInt(fields[1]);
                    valid(row.value>=0 && row.value<=(op==16?4096:4095),"Operand out of range");
                }
                rows.add(row);
            }
        }catch(IOException impossible){throw new AssertionError(impossible);}
        catch(NumberFormatException e){throw new IllegalArgumentException("Line "+at+" · Invalid number");}
        catch(IllegalArgumentException e){throw new IllegalArgumentException("Line "+at+" · "+e.getMessage());}
        valid(!rows.isEmpty(),"Enter a program");
        valid(bind==null && supplied.isEmpty(),"Missing or unknown input");
        Set<Integer> targets=new HashSet<>();
        for(Row r:rows)if(branch(r.op)){
            Integer index=labels.get(r.jump);
            valid(index!=null && index<rows.size(),"Line "+r.line+" · Invalid jump");
            targets.add(index);r.value=index;
        }
        int[] starts=new int[rows.size()];
        List<Row> lowered=new ArrayList<>();
        for(int i=0;i<rows.size();i++){
            Row r=rows.get(i);
            starts[i]=lowered.size();
            if(i+1<rows.size()&&!targets.contains(i+1)){
                for(int v=0;v<PAIRS.length;v++){
                    if(r.op==PAIRS[v][0] && rows.get(i+1).op==PAIRS[v][1]){
                        r.op=153+v;++i;break;
                    }
                }
            }
            lowered.add(r);
        }
        int delta=0;
        for(Object value:constants.keySet())if(value instanceof Long){
            long x=(long)value;
            long code=(x<<1)^(x>>63);
            int length=1;
            while((code&~127L)!=0){length++;code>>>=7;}
            delta+=length-8;
        }
        boolean packed=delta<0;
        ByteArrayOutputStream data=new ByteArrayOutputStream();
        data.write('V');data.write('M');data.write(packed?'6':'5');
        var(data,constants.size());
        for(Object value:constants.keySet()){
            if(value instanceof String){
                data.write(1);byte[] str=((String)value).getBytes(UTF);
                var(data,str.length);data.write(str,0,str.length);
            }else if(packed && value instanceof Long){
                long n=(long)value, z=(n<<1)^(n>>63);
                data.write(0);
                while((z&~127L)!=0){data.write(((int)z&127)|128);z>>>=7;}
                data.write((int)z);
            }else{
                data.write(value instanceof Double?2:0);
                long bits=value instanceof Double?Double.doubleToLongBits((double)value):(long)value;
                for(int j=0;j<8;j++){data.write((int)bits&255);bits>>>=8;}
            }
        }
        for(Row r:lowered){
            data.write(r.op);
            if(arg(r.op))var(data,branch(r.op)?starts[r.value]:r.value);
        }
        valid(data.size()<=LIMIT,"Program too large");
        return data.toByteArray();
    }
    static void var(ByteArrayOutputStream b,int x){
        while(x>=128){b.write((x&127)|128);x>>>=7;}b.write(x);
    }
    public List<Object> run(byte[] code){return new Machine(code).execute();}
}
