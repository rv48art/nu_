// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import android.content.Context;
import android.net.Uri;
import android.os.SystemClock;
import art.nu.home.FileSession;
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.json.JSONArray;
import static art.nu.files.Container.need;

/** Give scalar events to a nu_ source program. No pathname or URI is passed to the program. */
final class FileProgram {
    static final int INFO=0,LINES=1,BYTES=2,SIZE=65536,ROWS=8192,WIDTH=128;
    final String name,source,shortHash;
    final boolean supplied;
    private FileProgram(String name,byte[] buf,boolean custom)throws IOException {
        this.name=name;this.supplied=custom;
        shortHash=Container.hex(Container.sha().digest(buf)).substring(0,16);
        String text=StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(buf)).toString();
        need(text.indexOf('\0')<0&&!text.trim().isEmpty(),"Select a UTF-8 nu_ program.");
        source=text.startsWith("\ufeff")?text.substring(1):text;
    }

    static FileProgram sample(Context c)throws IOException {
        try(InputStream f=c.getAssets().open("Read.nu")){return read(f,"Read.nu",null,false);}
    }
    static FileProgram selected(Exchange doc,Uri uri)throws IOException {
        Exchange.content(uri);
        String filename=doc.name(uri);
        try(InputStream f=doc.resolver.openInputStream(uri)){
            need(f!=null,"Cannot read this program.");
            return read(f,filename,doc.codec,true);
        }
    }
    static FileProgram read(InputStream src,String name,Container codec,boolean custom)throws IOException {
        String suffix=Container.ext(name);
        need(suffix.equals("nu")||suffix.equals("nuapp"),"Select a .nu source file or a .nuapp containing .nu source.");
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        if(suffix.equals("nuapp")){
            Container.Info info=codec.decode(src,out,suffix,SIZE,null);
            need(info.ext.equals("nu"),"Only nu_ source can be used as a reader.");
            name=info.original();
        }else{
            byte[] buf=new byte[4096];int n;
            while((n=src.read(buf))!=-1) {
                need(n>0&&out.size()+n<=SIZE,"Use a nu_ program up to 64 KiB.");
                out.write(buf,0,n);
            }
            name=Container.safe(name.substring(0,name.length()-3))+".nu";
        }
        return new FileProgram(name,out.toByteArray(),custom);
    }
    String run(Exchange doc,int mode,Container.Progress watch)throws IOException {
        doc.check();
        Container.Info i=doc.info;
        need(i!=null&&doc.data!=null&&doc.data.length()==i.size,"Open the input file again.");
        need(mode==INFO||mode==LINES||mode==BYTES,"Choose an input mode.");
        if(mode==LINES)need(i.size<=4L*1024*1024,"Text mode accepts up to 4 MiB.");
        if(mode==BYTES)need(i.size<=ROWS*WIDTH,"Byte mode accepts up to 1 MiB.");
        Run execution=new Run(doc,new FileSession(doc.vm,source),watch);
        execution.emit(0,0,0,"",null);
        int n=0;
        if(mode!=INFO)try(BufferedInputStream stream=new BufferedInputStream(new FileInputStream(doc.data))){
            if(mode==BYTES){
                byte[] block=new byte[WIDTH];
                for(int got;(got=chunk(stream,block))!=0;)execution.emit(1,++n,got,"",block);
            }else{
                try(BufferedReader r=new BufferedReader(new InputStreamReader(stream,StandardCharsets.UTF_8.newDecoder()))){
                    int value=r.read();
                    if(value==0xfeff)value=r.read();
                    while(value>=0){
                        StringBuilder line=new StringBuilder();
                        while(value>=0&&value!='\n'&&value!='\r'){
                            need(value!=0&&line.length()<4096,"Use UTF-8 lines up to 4096 bytes without NUL.");
                            line.append((char)value);value=r.read();
                        }
                        if(value=='\r'){value=r.read();if(value=='\n')value=r.read();}
                        else if(value=='\n')value=r.read();
                        String s=line.toString();
                        int width=s.getBytes(StandardCharsets.UTF_8).length;
                        need(width<=4096,"Use UTF-8 lines up to 4096 bytes.");
                        execution.emit(1,++n,width,s,null);
                    }
                }
            }
        }
        execution.emit(2,n,0,"",null);
        return execution.text.length()==0?"Program finished without output.":execution.text.toString().trim();
    }
    static int chunk(InputStream src,byte[] block)throws IOException {
        int n=0;
        while(n<WIDTH){
            int count=src.read(block,n,WIDTH-n);
            if(count<0)break;
            need(count>0,"Input stopped.");
            n+=count;
        }
        return n;
    }
    static final class Run {
        final Exchange input;
        final FileSession vm;
        final Container.Progress progress;
        long delivered;
        final long until=SystemClock.elapsedRealtime()+15000;
        final StringBuilder text=new StringBuilder();
        Run(Exchange e,FileSession vm,Container.Progress progress){
            input=e;this.vm=vm;this.progress=progress;
        }
        void emit(int event,int index,int width,String line,byte[] bytes)throws IOException{
            input.check();
            need(index<=ROWS,"Use a file with up to 8192 records.");
            need(SystemClock.elapsedRealtime()<until,"The program reached its time limit.");
            Container.Info i=input.info;
            Object[] fields=Arrays.copyOf(new Object[]{event,index,i.kind,i.ext,i.size,i.hash,i.original(),width,line},
                                         bytes==null?9:9+WIDTH);
            if(bytes!=null)for(int j=0;j<WIDTH;j++)fields[9+j]=j<width?(bytes[j]&255):0;
            List<Object> results=vm.event(fields);
            if(!results.isEmpty()){
                String row=new JSONArray(results).toString();
                need(row!=null&&text.length()+row.length()+1<=65536,"The program produced too much text.");
                text.append(row).append('\n');
            }
            if(event==1)delivered+=width;
            if(progress!=null&&index%128==0)progress.update(event==2?i.size:delivered,i.size);
        }
    }
}
