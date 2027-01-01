// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import android.app.*;
import android.content.*;
import android.graphics.*;
import android.media.*;
import android.os.*;
import android.view.*;
import java.util.*;
import java.util.concurrent.atomic.*;
import java.io.*;
import java.nio.charset.StandardCharsets;

public final class Checks extends Instrumentation{
    int count;Files files;File qa;String where;
    public void onCreate(Bundle b){super.onCreate(b);start();}
    void say(String s){Bundle b=new Bundle();b.putString("stream",s+"\n");sendStatus(1,b);}
    void need(boolean yes,String title){if(!yes)throw new AssertionError(title);count++;}
    void ui(Runnable r){
        AtomicReference<Throwable> fail=new AtomicReference<>();
        runOnMainSync(()->{try{r.run();}catch(Throwable e){fail.set(e);}});
        if(fail.get()!=null)throw new AssertionError("UI",fail.get());
    }
    void shot(String name)throws IOException{
        waitForIdleSync();SystemClock.sleep(330);
        AtomicReference<Bitmap> pic=new AtomicReference<>();
        ui(()->{
            View v=files.frame;
            Bitmap b=Bitmap.createBitmap(v.getWidth(),v.getHeight(),Bitmap.Config.ARGB_8888);
            v.draw(new Canvas(b));pic.set(b);
        });
        try(OutputStream out=new FileOutputStream(new File(qa,name+".png"))){
            need(pic.get().compress(Bitmap.CompressFormat.PNG,100,out),"screenshot");
            pic.get().recycle();
        }
    }
    void copy(File src,String name)throws IOException{
        try(FileInputStream in=new FileInputStream(src);FileOutputStream out=new FileOutputStream(new File(qa,name))){
            byte[] buf=new byte[32768];int n;while((n=in.read(buf))!=-1)out.write(buf,0,n);
        }
    }
    void examples()throws Exception{
        String[] cases={"Paradise.nuimg","Scope.nuaud","Motion.nuvid","Square.nuapp","Note.nufile"};
        for(String name:cases){
            where="decode "+name;
            Exchange e=files.engine;
            ui(()->files.stopPreview());
            try(InputStream f=getContext().getAssets().open(name)){e.stage(f,name,null);}
            Container.Info info=e.info;
            need(e.encoded&&info.encoded().equals(name),"type "+name);
            ui(()->files.details());shot(info.label);
            where="decode/restore "+name;
            need(e.prepare(info.ext,true,null).length()==info.size,"correct bytes");
            if(info.kind==4){
                try{e.prepare(info.ext,false,null);throw new AssertionError("automatic export");}
                catch(IOException ok){need(ok.getMessage().contains("Confirm"),"manual only");}
            }
            File result=e.prepare(info.type,false,null);
            copy(result,"Android-"+name);
            try(InputStream f=new FileInputStream(result)){
                need(e.codec.decode(f,null,info.type,8<<20,null).hash.equals(info.hash),"encoded and verified");
            }
            if(info.kind==1){
                where="JPEG";
                File jpg=e.prepare("jpg",false,null);
                Bitmap check=BitmapFactory.decodeFile(jpg.getPath());
                need(check!=null&&check.getWidth()==1024&&check.getHeight()==1024,"JPEG size");check.recycle();
                copy(jpg,"Paradise.jpg");
                where="WebP";File webp=e.prepare("webp",false,null);
                need(webp.length()>0,"WebP");copy(webp,"Paradise.webp");
            }else if(info.kind==2||info.kind==3){
                where="WAV "+name;
                File audio=e.prepare("wav",false,null);
                need(audio.length()>44100,"PCM audio");
                try(RandomAccessFile r=new RandomAccessFile(audio,"r")){
                    need(r.readInt()==0x52494646,"RIFF header");
                    r.seek(40);need(Integer.reverseBytes(r.readInt())==audio.length()-44,"WAV length");
                }
                copy(audio,info.title+".wav");
                if(info.kind==3){
                    where="MP4";
                    File movie=e.prepare("mp4",false,null);
                    MediaExtractor check=new MediaExtractor();
                    try{check.setDataSource(movie.getPath());need(check.getTrackCount()==2,"MP4 video and audio");}
                    finally{check.release();}
                    copy(movie,"Motion.mp4");
                }
            }else if(info.kind==4){
                where="VM build";
                File nub=e.prepare("nub",true,null);
                byte[] compiled=java.nio.file.Files.readAllBytes(nub.toPath());
                need(e.vm.run(compiled).toString().equals("[144]"),"Square calculation");
                copy(nub,"Square.nub");
            }
            say("PASS "+name+" · "+info.hash.substring(0,12));
        }
    }
    void docs()throws Exception{
        Exchange e=files.engine;
        File ordinary=new File(qa,"paragraph.txt");
        try(Writer writer=new OutputStreamWriter(new FileOutputStream(ordinary),StandardCharsets.UTF_8)){
            for(int i=1;i<=2000;i++)writer.write("Section "+i+" of an ordinary note.\n");
        }
        Read r=Read.open(ordinary,"txt");
        need(!r.binary&&r.pages()>1&&r.page(0).startsWith("Section 1"),"text pages");
        need(r.page(r.pages()-1).contains("Section 2000"),"end of text");
        byte[] weird=new byte[3000];weird[200]=122;
        File unknown=new File(qa,"unknown.data");
        try(OutputStream out=new FileOutputStream(unknown)){out.write(weird);}
        need(Read.open(unknown,"bin").binary&&Read.hex(unknown,1).startsWith("00000200"),"hex viewer and offset");
        File office=new File(qa,"preview.docx");
        try(java.util.zip.ZipOutputStream out=new java.util.zip.ZipOutputStream(new FileOutputStream(office))){
            out.putNextEntry(new java.util.zip.ZipEntry("word/document.xml"));
            out.write(("<w:document xmlns:w=\"urn:test\"><w:body><w:p><w:r><w:t>Chapter nine</w:t></w:r></w:p></w:body></w:document>").getBytes(StandardCharsets.UTF_8));
            out.closeEntry();
        }
        need(Read.open(office,"docx").body.contains("Chapter nine"),"office preview");
        need(Read.open(office,"zip").body.contains("word/document.xml"),"archive preview");
        where="direct PDF open";
        ui(()->files.stopPreview());
        try(InputStream f=getContext().getAssets().open("Reading.pdf")){e.stage(f,"Reading.pdf",null);}
        need(!e.encoded&&e.info.ext.equals("pdf"),"Open ordinary PDF");
        ui(files::details);
        for(int p=0;p<2;p++){
            final int index=p;
            if(index>0)ui(()->files.preview.reader.show(index));
            AtomicBoolean ok=new AtomicBoolean();
            for(int n=0;n<100;n++){
                SystemClock.sleep(120);
                ui(()->{
                    Reader reader=files.preview.reader;
                    ok.set(reader!=null&&!reader.rendering&&reader.pages==2&&reader.page==index&&reader.image!=null);
                });
                if(ok.get())break;
            }
            need(ok.get(),"isolated PDF page "+index);shot("PDF"+(index+1));
        }
        ui(()->files.stopPreview());
        try(InputStream f=new FileInputStream(office)){e.stage(f,"preview.docx",null);}
        ui(files::details);shot("Document");
        say("PASS direct reader · PDF pages, office text, plain text, zip and hex");
    }
    static ByteArrayInputStream raw(String text){return new ByteArrayInputStream(text.getBytes(StandardCharsets.UTF_8));}
    void input()throws Exception{
        Exchange e=files.engine;
        FileProgram p=FileProgram.sample(files);
        need(!p.supplied&&p.name.equals("Read.nu"),"read example");
        String text="\ufeffone\r\ntwo\r三\n\nabc";
        e.stage(raw(text),"Notes.txt",null);
        need(p.run(e,0,null).endsWith("[0,0]"),"metadata");
        String output=p.run(e,1,null);
        need(output.endsWith("[5,12]"),"utf8 lines "+output);
        need(p.run(e,2,null).endsWith("[1,"+e.info.size+"]"),"raw byte size");
        ui(()->files.reader(p));shot("Reader");
        ui(()->{files.log=output;files.output(p,1);});shot("Output");
        File encoded=e.prepare("nufile",false,null);
        byte[] backup=java.nio.file.Files.readAllBytes(encoded.toPath());
        e.stage(new ByteArrayInputStream(backup),"Notes.nufile",null);
        need(e.encoded&&p.run(e,1,null).equals(output),"wrapped data");
        String code="# @slot event 0\nload @event\npush 1\nsub\njz record\nhalt\nrecord:\nload 8\nprint\nhalt\n";
        FileProgram custom=FileProgram.read(raw(code),"Lines.nu",e.codec,true);
        String rows=custom.run(e,1,null);
        need(rows.equals("[\"one\"]\n[\"two\"]\n[\"三\"]\n[\"\"]\n[\"abc\"]"),"custom reader "+rows);
        ByteArrayOutputStream prog=new ByteArrayOutputStream();
        e.codec.encode(raw(code),prog,"Lines.nu",code.getBytes(StandardCharsets.UTF_8).length,false,null);
        FileProgram packed=FileProgram.read(new ByteArrayInputStream(prog.toByteArray()),"Lines.nuapp",e.codec,true);
        need(packed.supplied&&packed.run(e,1,null).equals(rows),"packed code");
        ui(()->{files.reader(packed);files.confirm(packed,1);});
        waitForIdleSync();
        need(files.reading&&!files.busy,"approval required");
        sendKeyDownUpSync(KeyEvent.KEYCODE_BACK);
        waitForIdleSync();
        need(files.reading&&!files.busy,"cancel leaves input intact");
        ui(files::details);
        byte[] bytes=new byte[129];Arrays.fill(bytes,(byte)255);bytes[128]=42;
        e.stage(new ByteArrayInputStream(bytes),"Data.bin",null);
        FileProgram first=FileProgram.read(raw("load 0\npush 1\nsub\njz record\nhalt\nrecord:\nload 9\nprint\nload 10\nprint\nhalt\n"),"Bytes.nu",e.codec,true);
        need(first.run(e,2,null).equals("[255,255]\n[42,0]"),"zero padding");
        need(p.run(e,2,null).endsWith("[2,129]"),"byte count");
        try{p.run(e,1,null);throw new AssertionError("invalid UTF8");}catch(IOException ok){count++;}
        try{FileProgram.read(raw(code),"Lines.exe",e.codec,true);throw new AssertionError("host code");}catch(IOException ok){count++;}
        for(String bad:new String[]{"a\0b",new String(new char[4097]).replace('\0','x'),new String(new char[8193]).replace('\0','\n')}){
            e.stage(raw(bad),"Notes.txt",null);
            try{p.run(e,1,null);throw new AssertionError("invalid record");}catch(IOException ok){count++;}
        }
        try{FileProgram.read(raw("loop:\njmp loop\n"),"Loop.nu",e.codec,true).run(e,0,null);throw new AssertionError("unbounded loop");}catch(IllegalArgumentException ok){count++;}
        say("PASS approved file input · metadata, lines, raw bytes, wrapped programs, cancellation and limits");
    }
    @Override public void onStart(){
        boolean passed=false;
        try{
            where="lab";
            need(Build.FINGERPRINT.contains("generic")||Build.HARDWARE.startsWith("ranchu")||Build.PRODUCT.contains("sdk"),"emulator-only test");
            qa=new File(getTargetContext().getExternalFilesDir(null),"local-checks");qa.mkdirs();
            Intent i=new Intent(getTargetContext(),Files.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TASK);
            files=(Files)startActivitySync(i);shot("Home");
            need(files.home&&files.engine!=null,"initial screen");
            Exchange e=files.engine;
            int[][] rules={{1,2,0,0,0,0},{1,0,2,0,0,0},{1,0,2,2,0,0},{3,0,0,0,3,3},{1,0,0,0,0,0}};
            where="nu_ policy";
            for(int k=1;k<=5;k++)for(int t=0;t<6;t++){
                need(e.decide(k,t,true,true)==rules[k-1][t],"rule");
                need(e.decide(k,t,false,true)==0,"verification");
                need(e.decide(k,t,true,false)==0,"conversion support");
            }
            examples();
            where="documents";docs();
            where="file input";input();
            where="damage";
            byte[] data=java.nio.file.Files.readAllBytes(new File(qa,"Android-Square.nuapp").toPath());
            for(int n=0;n<data.length;n++){
                byte[] broken=data.clone();broken[n]^=1;
                try{e.codec.decode(new ByteArrayInputStream(broken),null,"nuapp",1024,null);throw new AssertionError("corrupt "+n);}
                catch(IOException ok){count++;}
            }
            ui(files::start);need(files.home,"return");
            passed=true;
        }catch(Throwable failure){say("FAILED "+where+"\n"+android.util.Log.getStackTraceString(failure));}
        finally{
            if(files!=null)ui(files::finish);
            Bundle result=new Bundle();result.putString("stream",(passed?"PASS":"FAIL")+" nu_ Files · "+count+" checks\n");
            finish(passed?Activity.RESULT_OK:Activity.RESULT_CANCELED,result);
        }
    }
}
