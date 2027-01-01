// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;

/** One signed, offline nu_ VM per app. No file names, URLs, source code,
 * device events or platform permissions can be supplied by a saved game. */
final class NuScene {
    static final int COLD=0,TICK=1,DOWN=2,MOVE=3,UP=4,TAP=5,BACK=6,PAUSE=7,RESUME=8,CANCEL=9,RESULT=10,ZOOM=11;
    static final int MAX_SAVE=500;
    interface Output {
        void signal(String name,NuScene s);
        void save(byte[] state);
    }
    final Machine vm;
    final Output output;
    final Object[] input=new Object[10];
    List<Object> data;
    int pos,base;
    long seq;
    boolean active;
    NuScene(byte[] code,Output output){vm=new Machine(code);this.output=output;}
    void boot(byte[] state,long day){
        Object[] fields=new Object[10+MAX_SAVE];Arrays.fill(fields,0L);
        fields[7]=day;
        if(state!=null&&state.length>=8&&state.length<=8+MAX_SAVE*9){
            try(DataInputStream d=new DataInputStream(new ByteArrayInputStream(state))){
                Nu.valid(d.readInt()==0x4e555331,"Bad save");
                int n=d.readInt();Nu.valid(n>=0&&n<=MAX_SAVE&&state.length==8+9*n,"Save length");
                for(int i=0;i<n;++i){
                    int kind=d.readUnsignedByte();
                    if(kind==0){long v=d.readLong();Nu.valid(v!=Long.MIN_VALUE,"Save value");fields[10+i]=v;}
                    else{double v=d.readDouble();Nu.valid(kind==1&&Double.isFinite(v),"Save value");fields[10+i]=v;}
                }
                fields[9]=(long)n;
            }catch(RuntimeException|IOException e){Arrays.fill(fields,9,fields.length,0L);}
        }
        run(fields);
    }
    void event(int kind,int action,int x,int y,int pointer,int dt,int force,long day,long ms,int detail){
        Nu.valid(kind>=1&&kind<=ZOOM,"Unknown app event");
        input[0]=kind;input[1]=action;input[2]=x;input[3]=y;input[4]=pointer;
        input[5]=dt;input[6]=force;input[7]=day;input[8]=ms;input[9]=detail;
        run(input);
    }
    void run(Object[] fields){
        Nu.valid(!active,"Nested event");active=true;
        data=vm.event(fields);pos=0;++seq;
        while(pos<data.size()){
            Object marker=data.get(pos++);
            Nu.valid(marker instanceof String,"Expected output command");
            String name=(String)marker;
            if(name.equals("view")){base=pos;Nu.valid(base<data.size(),"Empty view");active=false;return;}
            if(name.equals("save")){write();continue;}
            if(output!=null)output.signal(name,this);else throw new IllegalStateException(name);
        }
        throw new IllegalStateException("Missing view");
    }
    void write(){
        int n=take();
        Nu.valid(n>=0&&n<=MAX_SAVE&&pos+n<=data.size(),"Save size");
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        try(DataOutputStream d=new DataOutputStream(b)){
            d.writeInt(0x4e555331);d.writeInt(n);
            for(int i=0;i<n;++i){
                Object value=data.get(pos++);
                if(value instanceof Long){d.writeByte(0);d.writeLong((Long)value);}
                else if(value instanceof Double){d.writeByte(1);d.writeDouble((Double)value);}
                else throw new IllegalStateException("Only local numeric saves");
            }
        }catch(IOException err){throw new IllegalStateException(err);}
        if(output!=null)output.save(b.toByteArray());
    }
    int take(){return ((Number)data.get(pos++)).intValue();}
    double value(){return ((Number)data.get(pos++)).doubleValue();}
    String words(){return (String)data.get(pos++);}
    int size(){return data.size()-base;}
    long n(int at){return ((Number)data.get(base+at)).longValue();}
    int i(int at){return ((Number)data.get(base+at)).intValue();}
    float f(int at){return ((Number)data.get(base+at)).floatValue();}
    String s(int at){return (String)data.get(base+at);}
    boolean yes(int at){return i(at)!=0;}
    static byte[] read(InputStream file,int max)throws IOException{
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        try(InputStream f=file){
            byte[] buf=new byte[16384];int n;
            while((n=f.read(buf))!=-1){if(b.size()+n>max)throw new IOException();b.write(buf,0,n);}
        }
        return b.toByteArray();
    }
}
