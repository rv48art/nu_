// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import static art.nu.home.Nu.valid;
import java.io.*;
import java.util.*;
import java.nio.*;
import java.nio.charset.*;
import java.util.zip.*;

/** Interpreter for unsigned VM5, VM6 and zlib-packed NZ1 user programs. */
final class Machine {
    static final int MAX=1048576;
    static final Charset UTF=StandardCharsets.UTF_8;
    private final ByteBuffer in;
    private int count=0,sp=0,pc=0,depth=0,bytes=0,steps=1000000,alloc=12*MAX;
    private final int[] op,arg;
    private final Object[] constants,stack=new Object[4096];
    private Object[] mem=new Object[4096];
    private final Object[][] saved=new Object[32][];
    private final int[] returns=new int[32];
    private final ArrayList<Object> output=new ArrayList<>();

    private static byte[] unpack(byte[] data){
        valid(data!=null&&data.length>=4&&data.length<=MAX,"Invalid program size");
        if(data[0]!='N'||data[1]!='Z'||data[2]!='1')return data;
        Inflater zip=new Inflater();
        try{
            zip.setInput(data,3,data.length-3);
            byte[] buf=new byte[MAX+1];
            int pos=0;
            while(!zip.finished()){
                int len=zip.inflate(buf,pos,buf.length-pos);
                valid(len>0 && pos+len<=MAX,"Invalid compressed program");
                pos+=len;
            }
            valid(zip.getRemaining()==0 && pos>=4,"Invalid compressed program");
            return Arrays.copyOf(buf,pos);
        }catch(DataFormatException e){throw new IllegalArgumentException("Invalid compressed program");}
        finally{zip.end();}
    }
    private int read(){
        valid(in.hasRemaining(),"Truncated bytecode");
        return in.get()&255;
    }
    private long var(int length){
        long x=0;
        for(int i=0;i<length;i++){
            int b=read();
            if(i==9)valid(b<=1,"Integer overflow");
            x|=(long)(b&127)<<(7*i);
            if(b<128){valid(i==0||b!=0,"Invalid number encoding");return x;}
        }
        throw new IllegalArgumentException("Operand overflow");
    }
    private int limit(int max){
        long x=var(5);valid(x>=0 && x<=max,"Operand outside range");return (int)x;
    }
    private long word(){
        valid(in.remaining()>=8,"Truncated constant");
        return in.getLong();
    }
    Machine(byte[] data){
        in=ByteBuffer.wrap(unpack(data)).order(ByteOrder.LITTLE_ENDIAN);
        valid(read()=='V'&&read()=='M',"Expected VM5, VM6 or NZ1 bytecode");
        int ver=read();
        valid(ver=='5'||ver=='6',"Unsupported VM version");
        constants=new Object[limit(4096)];
        for(int i=0;i<constants.length;i++){
            int t=read();
            if(t==0){
                long n=ver=='6'?var(10):word();
                if(ver=='6') n=(n>>>1)^-(n&1);
                constants[i]=integer(n);
            }else if(t==2)constants[i]=finite(Double.longBitsToDouble(word()));
            else if(t==1){
                int len=limit(4096);valid(in.remaining()>=len,"Truncated text");
                byte[] raw=new byte[len];in.get(raw);
                String s=new String(raw,UTF);
                valid(s.indexOf(0)<0&&Arrays.equals(s.getBytes(UTF),raw),"Invalid text");
                constants[i]=s;
            }else throw new IllegalArgumentException("Invalid constant type");
        }
        op=new int[Math.min(65536,in.remaining())];arg=new int[op.length];
        while(in.hasRemaining()){
            valid(count<op.length,"Instruction limit");
            int v=op[count]=read();
            valid(v<=28||v>=128&&v<=157,"Unknown operation");
            if(Nu.arg(v)){
                int max=Nu.branch(v)?65535:v==1?constants.length-1:v==16?4096:4095;
                arg[count]=limit(max);
            }
            ++count;
        }
        valid(count>0,"Empty bytecode");
        for(int i=0;i<count;i++)if(Nu.branch(op[i]))valid(arg[i]<count,"Invalid jump");
    }
    private static Long integer(long n){valid(n!=Long.MIN_VALUE,"Integer outside language range");return n;}
    private static Double finite(double n){valid(Double.isFinite(n),"Number outside range");return n;}
    private static double number(Object n){valid(n instanceof Number,"Expected a number");return ((Number)n).doubleValue();}
    private static long whole(Object n){valid(n instanceof Long,"Expected an integer");return (long)n;}
    private static Object[] list(Object n){valid(n instanceof Object[],"Expected an array");return (Object[])n;}
    private void budget(int n){steps-=n;valid(steps>=0 && !Thread.currentThread().isInterrupted(),"Execution limit reached");}
    private void reserve(int n){alloc-=n;valid(alloc>=0,"Allocation limit reached");}
    private void push(Object o){valid(sp<stack.length,"Stack limit");valid(o!=null,"Missing value");stack[sp++]=o;}
    private Object pop(){valid(sp>0,"Not enough values on the stack");Object v=stack[--sp];stack[sp]=null;return v;}
    private Object[] take(int n){
        valid(sp>=n,"Not enough values on the stack");
        reserve(24+n*8);Object[] items=Arrays.copyOfRange(stack,sp-n,sp);
        Arrays.fill(stack,sp-n,sp,null);sp-=n;return items;
    }
    private static boolean truth(Object o){
        if(o instanceof String)return !((String)o).isEmpty();
        if(o instanceof Number)return number(o)!=0;
        return list(o).length!=0;
    }
    private static int idx(Object key,int len){
        long n=whole(key);
        if(n<0)n+=len;
        valid(n>=0 && n<len,"Index outside range");return (int)n;
    }
    private static int compare(Object a,Object b){
        if(a instanceof Long && b instanceof Long)return Long.compare(whole(a),whole(b));
        double x=number(a),y=number(b);
        if(a.getClass()!=b.getClass() && Math.max(Math.abs(x),Math.abs(y))>=9007199254740992.0){
            java.math.BigDecimal u=a instanceof Long?java.math.BigDecimal.valueOf(whole(a)):new java.math.BigDecimal(x);
            java.math.BigDecimal v=b instanceof Long?java.math.BigDecimal.valueOf(whole(b)):new java.math.BigDecimal(y);
            return u.compareTo(v);
        }
        return x<y?-1:x>y?1:0;
    }
    private Object binary(int which,Object left,Object right){
        if(which==4 && left instanceof String && right instanceof String){
            String a=(String)left,b=(String)right;
            valid(a.codePointCount(0,a.length())+b.codePointCount(0,b.length())<=4096,"Text is too long");
            reserve((a.length()+b.length())*2+32);return a+b;
        }
        boolean ints=left instanceof Long && right instanceof Long;
        double a=number(left),b=number(right);
        if(which==7||which==8||which==24)valid(b!=0,"Division by zero");
        if(which==9||which==10||which>=20&&which<=23){
            int d=compare(left,right);
            boolean yes=which==9?d<0:which==10?d==0:which==20?d<=0:which==21?d>0:which==22?d>=0:d!=0;
            return yes?1L:0L;
        }
        if(ints && which!=24){
            long l=whole(left),r=whole(right);
            switch(which){
                case 4:return integer(Math.addExact(l,r));
                case 5:return integer(Math.subtractExact(l,r));
                case 6:return integer(Math.multiplyExact(l,r));
                case 7:return integer(Math.floorDiv(l,r));
                case 8:return integer(Math.floorMod(l,r));
            }
        }
        switch(which){
            case 4:return finite(a+b);
            case 5:return finite(a-b);
            case 6:return finite(a*b);
            case 7:case 8:
                double mod=a%b;
                double div=(a-mod)/b;
                if(mod!=0 && (b<0)!=(mod<0)){mod+=b;div--;}
                if(which==8)return finite(mod==0?Math.copySign(0.0,b):mod);
                double floor=Math.floor(div);
                return finite(div==0?Math.copySign(0.0,a/b):(div-floor>0.5?floor+1:floor));
            case 24:return finite(a/b);
            default:throw new IllegalArgumentException("Unknown arithmetic");
        }
    }
    private Object[] vector(Object o){
        Object[] v=list(o);
        valid(v.length>=1&&v.length<=256,"Expected 1 to 256 values");
        for(Object x:v)number(x);return v;
    }
    private Object[] matrix(Object o){
        Object[] m=list(o);valid(m.length>0&&m.length<=64,"Invalid matrix height");
        int len=vector(m[0]).length;
        valid(len<=64,"Invalid matrix width");
        for(Object row:m)valid(vector(row).length==len,"Matrix rows have different lengths");
        return m;
    }
    private Object[] make(int n){reserve(n*32+24);return new Object[n];}
    private Object algebra(int v){
        if(v==150||v==151){
            Object[] b=v==150?matrix(pop()):null;
            Object[] a=matrix(pop());
            int n=a.length,width=list(a[0]).length;
            if(v==151){
                budget(n*width);
                Object[] c=make(width);
                for(int j=0;j<width;j++){
                    Object[] row=make(n);c[j]=row;
                    for(int i=0;i<n;i++)row[i]=finite(number(list(a[i])[j]));
                }
                return c;
            }
            valid(width==b.length,"Matrix dimensions do not match");
            int cols=list(b[0]).length;budget(n*cols*width);
            Object[] c=make(n);
            for(int i=0;i<n;i++){
                Object[] row=make(cols);c[i]=row;
                for(int j=0;j<cols;j++){
                    double x=0;
                    for(int k=0;k<width;k++)x+=number(list(a[i])[k])*number(list(b[k])[j]);
                    row[j]=finite(x);
                }
            }
            return c;
        }
        Object[] b=v==148?vector(pop()):null;
        Object[] a=vector(pop());
        valid(v==152||a.length==3,"Expected a 3-vector");budget(a.length);
        Object[] result=make(a.length);
        if(v==148){
            valid(b.length==3,"Expected a 3-vector");
            for(int i=0;i<3;i++){
                int j=(i+1)%3,k=(i+2)%3;
                result[i]=finite(number(a[j])*number(b[k])-number(a[k])*number(b[j]));
            }
            return result;
        }
        double high=v==149?0:-Double.MAX_VALUE;
        for(Object x:a)high=Math.max(high,v==149?Math.abs(number(x)):number(x));
        valid(v!=149||high!=0,"Cannot normalize a zero vector");
        double sum=0;
        for(int i=0;i<a.length;i++){
            double x=number(a[i]);double n=v==149?x/high:Math.exp(x-high);
            result[i]=finite(n);
            sum+=v==149?n*n:n;
        }
        if(v==149)sum=Math.sqrt(sum);
        for(int i=0;i<result.length;i++)result[i]=finite(number(result[i])/sum);
        return result;
    }
    private Object special(int v){
        if(v>=148)return algebra(v);
        if(v==137){
            Object b=pop(),a=pop();valid(a instanceof String&&b instanceof String,"Expected two strings");
            return a.equals(b)?1L:0L;
        }
        if(v==138||v>=141&&v<=144){
            Object[] items=list(pop());
            valid(v==138||items.length>0,"Expected a non-empty array");
            budget(items.length);
            double result=v==142?Double.MAX_VALUE:v==143?-Double.MAX_VALUE:0;
            for(Object o:items){
                double n=number(o);
                result=v==142?Math.min(result,n):v==143?Math.max(result,n):result+n;
                valid(Double.isFinite(result),"Number outside range");
            }
            if(v==141||v==144)result/=items.length;
            if(v==144){
                double total=0;
                for(Object o:items){double d=number(o)-result;total+=d*d;}
                result=total/items.length;
            }
            return finite(result);
        }
        if(v==146||v==147){
            double x=number(pop());
            if(v==146)return finite(Math.max(0.0,x));
            double t=Math.exp(-Math.abs(x));return finite(x>=0?1/(1+t):t/(1+t));
        }
        int k=v==128||v==132?1:v==129||v==131||v==133||v==134?2:
                v==130||v==135?3:v==136||v==139?4:6;
        Object[] a=take(k);
        double[] x=new double[k];
        for(int i=0;i<k;i++)x[i]=number(a[i]);
        switch(v){
            case 128:return binary(6,a[0],a[0]);
            case 129:return finite(Math.hypot(x[0],x[1]));
            case 130:return binary(4,a[0],binary(4,a[1],a[2]));
            case 131:return finite(x[0]/2+x[1]/2);
            case 132:if(a[0] instanceof Long)return integer(Math.abs(whole(a[0])));return finite(Math.abs(x[0]));
            case 133:return compare(a[0],a[1])<=0?a[0]:a[1];
            case 134:return compare(a[0],a[1])>=0?a[0]:a[1];
            case 135:
                valid(compare(a[1],a[2])<=0,"Invalid clamp bounds");
                return compare(a[0],a[1])<0?a[1]:compare(a[0],a[2])>0?a[2]:a[0];
            case 136:return finite(Math.hypot(x[0]-x[2],x[1]-x[3]));
            case 139:return finite(x[0]*x[2]+x[1]*x[3]);
            case 140:return finite(Math.hypot(Math.hypot(x[0]-x[3],x[1]-x[4]),x[2]-x[5]));
            case 145:return finite(x[0]*x[3]+x[1]*x[4]+x[2]*x[5]);
            default:throw new IllegalArgumentException("Invalid extension");
        }
    }
    // Keep the floating point opcodes together. A separate dispatch avoids
    // ambiguous tail merging across stack updates in the Android compiler.
    private void unaryMath(int opcode){
        double value=number(pop());
        double result=opcode==25?Math.sqrt(value):opcode==26?Math.sin(value):Math.cos(value);
        push(finite(result));
    }
    // A trusted, APK-bundled nu_ program can own a session. Each event receives
    // scalar inputs in low slots. Higher memory belongs to its running program.
    // Output is valid until the next event. A failed frame invalidates this VM.
    private boolean runningFrame;
    List<Object> event(Object... fields){
        valid(!runningFrame && depth==0 && sp==0 && fields.length<=512,"Invalid frame");
        runningFrame=true;
        for(int i=0;i<fields.length;i++){
            Object v=fields[i];
            if(v instanceof Integer)v=((Integer)v).longValue();
            if(v instanceof Long)integer((long)v);
            else if(v instanceof Double)finite((double)v);
            else valid(v instanceof String && ((String)v).getBytes(UTF).length<=4096,"Invalid event input");
            mem[i]=v;
        }
        steps=1000000;alloc=12*MAX;bytes=pc=0;output.clear();
        List<Object> result=execute();
        valid(sp==0,"Event left values on stack");
        runningFrame=false;
        return result;
    }

    List<Object> execute(){
        try{
            int pending=-1;
            for(;;){
                budget(1);
                int o,a;
                if(pending>=0){o=pending;pending=-1;a=0;}
                else{
                    valid(pc<count,"Missing halt");
                    o=op[pc];a=arg[pc++];
                    if(o>=153){int[] pair=Nu.PAIRS[o-153];o=pair[0];pending=pair[1];}
                }
                if(o==0){valid(depth==0,"Halt inside call");return output;}
                if(o==1)push(constants[a]);
                else if(o==2)push(mem[a]);
                else if(o==3)mem[a]=pop();
                else if(o>=4&&o<=10||o>=20&&o<=24){
                    Object b=pop();push(binary(o,pop(),b));
                }else if(o==11){
                    Object v=pop();valid(!(v instanceof Object[]),"Print a scalar value");
                    bytes+=v.toString().getBytes(UTF).length;
                    valid(bytes<=65536 && output.size()<4096,"Output limit");output.add(v);
                }else if(o==12)pc=a;
                else if(o==13){if(!truth(pop()))pc=a;}
                else if(o==14){
                    valid(depth<32,"Call depth limit");
                    returns[depth]=pc;saved[depth++]=mem;
                    reserve(32768);mem=new Object[4096];pc=a;
                }else if(o==15){
                    valid(depth>0,"Return outside call");
                    pc=returns[--depth];mem=saved[depth];saved[depth]=null;
                }else if(o==16)push(take(a));
                else if(o==17){
                    Object key=pop(),data=pop();
                    if(data instanceof String){
                        String s=(String)data;
                        int pos=idx(key,s.codePointCount(0,s.length()));
                        push(new String(Character.toChars(s.codePointAt(s.offsetByCodePoints(0,pos)))));
                    }else{Object[] values=list(data);push(values[idx(key,values.length)]);}
                }else if(o==18){
                    Object data=pop();
                    if(data instanceof String){String s=(String)data;push((long)s.codePointCount(0,s.length()));}
                    else push((long)list(data).length);
                }else if(o==19)pop();
                else if(o==25||o==26||o==27){
                    unaryMath(o);
                }else if(o==28){
                    Object x=pop(),i=pop();Object[] target=list(pop());
                    valid(!(x instanceof Object[]),"Only scalars can be assigned");target[idx(i,target.length)]=x;
                }else push(special(o));
            }
        }catch(ArithmeticException e){throw new IllegalArgumentException("Arithmetic limit at step "+pc);}
    }
}
