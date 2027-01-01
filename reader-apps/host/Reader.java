// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import art.nu.files.Container;
import java.io.*;
import java.util.*;
import java.nio.*;
import java.nio.charset.*;
import java.security.*;
import static art.nu.files.Container.need;

/** A single input snapshot. No URI or filesystem API is available to the VM. */
final class Reader {
    private static final byte[] MAGIC={'n','u','_','F',13,10,26,1};
    static final int INFO=0,LINES=1,BYTES=2;
    static final int[] MAX={64<<20,4<<20,1<<20};
    static final String[] MODES={"File details","Text lines","Raw bytes"};
    static final String[] SIZES={"64 MiB","4 MiB","1 MiB"};
    private final StringBuilder output=new StringBuilder();
    private final Machine vm;
    private final int mode;
    private long deadline;
    private int printed;
    private Container.Info file;
    private String sha;

    Reader(byte[] code,int selected){
        vm=new Machine(code);
        mode=selected;
    }

    private void emit(int event,int index,int width,String line,byte[] buf,int off)throws IOException {
        need(!Thread.currentThread().isInterrupted()&&System.nanoTime()-deadline<0,"Processing stopped. Try a smaller input.");
        need(index<=8192,"Choose a file with at most 8,192 records.");
        Object[] fields=Arrays.copyOf(new Object[]{event,index,file.kind,file.ext,file.size,sha,file.original(),width,line},buf==null?9:137);
        if(buf!=null)for(int i=0;i<128;++i)fields[9+i]=i<width?buf[off+i]&255:0;
        for(Object value:vm.event(fields)){
            String s=value.toString();
            printed+=s.getBytes(StandardCharsets.UTF_8).length+1;
            need(printed<=65536,"The program produced over 64 KiB of text.");
            output.append(s).append('\n');
        }
    }

    String read(InputStream input,String name,Container codec)throws IOException{
        BufferedInputStream stream=new BufferedInputStream(input,65536);
        stream.mark(8);
        byte[] head=new byte[8];
        for(int i=0;i<head.length;i++){
            int b=stream.read();
            if(b<0)break;
            head[i]=(byte)b;
        }
        stream.reset();
        String ext=Container.ext(name);
        boolean encoded=codec.encoded(ext);
        ByteArrayOutputStream data=mode==INFO?null:new ByteArrayOutputStream();
        if(encoded||Arrays.equals(head,MAGIC)){
            need(encoded||ext.length()==0||ext.equals("bin"),"Check the nu_ extension.");
            file=codec.decode(stream,data,encoded?ext:null,MAX[mode],null);
            sha=file.hash;
        }else{
            MessageDigest h=Container.sha();
            byte[] buf=new byte[65536];
            int n,total=0;
            while((n=stream.read(buf))!=-1){
                need(n>0&&n<=MAX[mode]-total&&!Thread.currentThread().isInterrupted(),"Input stopped or larger than "+SIZES[mode]+".");
                total+=n;
                h.update(buf,0,n);
                if(data!=null)data.write(buf,0,n);
            }
            file=codec.describe(name,total,true);
            StringBuilder id=new StringBuilder(64);
            for(byte b:h.digest())id.append(String.format(Locale.ROOT,"%02x",b&255));
            sha=id.toString();
        }
        deadline=System.nanoTime()+15000000000L;
        emit(0,0,0,"",null,0);
        int count=0;
        if(data!=null){
            byte[] bytes=data.toByteArray();
            if(mode==LINES){
                int pos=bytes.length>=3&&bytes[0]==-17&&bytes[1]==-69&&bytes[2]==-65?3:0;
                while(pos<bytes.length){
                    int begin=pos;
                    while(pos<bytes.length&&bytes[pos]!=13&&bytes[pos]!=10){
                        need(bytes[pos]!=0&&pos-begin<4096,"Use UTF-8 lines without NUL and up to 4,096 bytes.");
                        pos++;
                    }
                    int len=pos-begin;
                    String line;
                    try{line=StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes,begin,len)).toString();}
                    catch(CharacterCodingException e){throw new IOException("Choose a UTF-8 text file.");}
                    emit(1,++count,len,line,null,0);
                    if(pos<bytes.length&&bytes[pos++]==13&&pos<bytes.length&&bytes[pos]==10)pos++;
                }
            }else{
                for(int pos=0;pos<bytes.length;pos+=128)emit(1,++count,Math.min(128,bytes.length-pos),"",bytes,pos);
            }
        }
        emit(2,count,0,"",null,0);
        return output.toString();
    }
    String description(){return file.original()+"   /   "+file.size+" B";}
}
