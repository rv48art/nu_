// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import art.nu.home.Nu;
import android.content.*;
import android.content.res.AssetManager;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.webkit.MimeTypeMap;
import java.io.*;
import java.util.*;
import java.nio.charset.StandardCharsets;
import static art.nu.files.Container.need;

/** Each task has a private working set. Never open an embedded path or launch a package. */
final class Exchange implements AutoCloseable {
    static final String[] MIME={"","image/x-nu-image","audio/x-nu-audio","video/x-nu-video","application/x-nu-program","application/x-nu-file"};
    final File scratch;
    final Container codec;
    final Nu vm;
    final String policy;
    final ContentResolver resolver;
    File data;
    Container.Info info;
    boolean encoded;
    volatile boolean cancelled;
    String notice="";
    Exchange(Context ctx)throws IOException{
        resolver=ctx.getContentResolver();
        File base=new File(ctx.getCacheDir(),"exchange");base.mkdirs();
        scratch=new File(base,UUID.randomUUID().toString());
        need(scratch.mkdir(),"Cannot create a temporary folder.");
        AssetManager assets=ctx.getAssets();
        codec=new Container(assets.open("types.tsv"));
        vm=new Nu(assets.open("tokens.txt"));
        policy=read(assets.open("Export.nu"),16384);
    }
    static String read(InputStream src,int limit)throws IOException{
        byte[] buf=new byte[4096];int n;
        try(InputStream f=src;ByteArrayOutputStream text=new ByteArrayOutputStream()){
            while((n=f.read(buf))!=-1){
                need(text.size()+n<=limit,"Text exceeds the supported size.");
                text.write(buf,0,n);
            }
            return text.toString("UTF-8");
        }
    }
    static void sweep(File cache){
        File base=new File(cache,"exchange");
        File[] list=base.listFiles();
        if(list!=null)for(File dir:list)if(dir.getName().matches("[a-f0-9-]{36}")&&System.currentTimeMillis()-dir.lastModified()>86400000L)erase(dir);
    }
    static void erase(File dir){
        File[] list=dir.listFiles();
        if(list!=null)for(File file:list)if(file.isFile())file.delete();
        dir.delete();
    }
    void check()throws IOException{
        if(cancelled||Thread.currentThread().isInterrupted())throw new InterruptedIOException("Cancelled.");
    }
    void drop(){
        File[] list=scratch.listFiles();
        if(list!=null)for(File f:list)if(f.isFile())f.delete();
        data=null;info=null;encoded=false;notice="";
    }
    public void close(){cancelled=true;erase(scratch);}
    int decide(int k,int target,boolean verified,boolean supported)throws IOException{
        Map<String,String> p=new HashMap<>();
        p.put("kind",Integer.toString(k));p.put("target",Integer.toString(target));
        p.put("verified",verified?"1":"0");p.put("supported",supported?"1":"0");
        List<Object> out=vm.run(vm.compile(policy,p));
        need(out.size()==1&&out.get(0) instanceof Long,"Missing local nu_ policy.");
        return ((Long)out.get(0)).intValue();
    }
    String mime(String ext){
        for(int i=1;i<=5;i++)if(codec.type[i].equals(ext))return MIME[i];
        if(ext.equals("wav"))return "audio/wav";
        if(ext.equals("nu"))return "text/plain";
        if(ext.equals("apk"))return "application/vnd.android.package-archive";
        String known=MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
        return known==null?"application/octet-stream":known;
    }
    static void content(Uri u)throws IOException{
        need(u!=null&&"content".equals(u.getScheme())&&u.getAuthority()!=null&&!u.getAuthority().isEmpty(),"Choose a local file through Android Files.");
    }
    String name(Uri u)throws IOException{
        content(u);
        try(Cursor c=resolver.query(u,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){
            if(c!=null&&c.moveToFirst()&&!c.isNull(0)){
                String name=c.getString(0);
                if(name!=null&&name.length()<=1024&&!name.trim().isEmpty())return name;
            }
        }
        throw new IOException("Android could not read this selection. Try a local copy.");
    }
    long room(){return Math.max(0,scratch.getUsableSpace()-(64L<<20));}
    void open(Uri u,Container.Progress watch)throws IOException{
        String name=name(u);
        try(InputStream src=resolver.openInputStream(u)){
            need(src!=null,"Cannot read this document.");
            stage(src,name,watch);
        }
    }
    void stage(InputStream stream,String name,Container.Progress watch)throws IOException{
        drop();check();
        String suffix=Container.ext(name);
        boolean nu=codec.encoded(suffix);
        File tmp=new File(scratch,"private.part");
        try(BufferedInputStream src=new BufferedInputStream(stream,131072);OutputStream out=new BufferedOutputStream(new FileOutputStream(tmp),131072)){
            src.mark(16);
            byte[] head=new byte[8];int count=0;
            while(count<8){
                int n=src.read(head,count,8-count);if(n<0)break;if(n==0)break;count+=n;
            }
            src.reset();
            boolean magic=Arrays.equals(head,Container.MAGIC);
            if(nu||magic){
                need(nu||suffix.isEmpty()||suffix.equals("bin"),"This filename does not match the nu_ container type.");
                info=codec.decode(src,out,nu?suffix:null,room(),watch);
                encoded=true;
            }else{
                MessageDigestHolder result=transfer(src,out,Math.min(Container.LIMIT,room()),-1,watch);
                Container.Info i=codec.describe(name,result.bytes,true);
                info=new Container.Info(i.kind,i.title,i.ext,i.size,result.hash,codec);
                if(!codec.kind.containsKey(suffix))notice="Unknown type. You can preserve the bytes as a .bin file.";
            }
        }catch(Exception e){tmp.delete();info=null;throw e;}
        check();
        File dest=new File(scratch,"source."+info.ext);
        need(tmp.renameTo(dest),"Cannot stage this file.");data=dest;
    }
    static final class MessageDigestHolder{
        final long bytes;
        final String hash;
        MessageDigestHolder(long b,String h){bytes=b;hash=h;}
    }
    MessageDigestHolder transfer(InputStream src,OutputStream dst,long limit,long size,Container.Progress watch)throws IOException{
        byte[] buf=new byte[131072];long n=0;int got;
        java.security.MessageDigest sha=Container.sha();
        while((got=src.read(buf))!=-1){
            check();if(got==0)throw new IOException("Cannot read the selected file.");
            n+=got;need(n<=limit,"File exceeds the free space or 8 GiB limit.");
            sha.update(buf,0,got);dst.write(buf,0,got);
            if(watch!=null)watch.update(n,size);
        }
        need(size<0||n==size,"Selection changed during export.");
        return new MessageDigestHolder(n,Container.hex(sha.digest()));
    }
    int target(String ext){
        if(ext.equals(info.type))return -1;
        if(ext.equals(info.ext))return 0;
        if(info.kind==1&&Media.BITMAP.contains(info.ext)&&Arrays.asList("jpg","png","webp").contains(ext))return 1;
        if(ext.equals("wav")&&(Media.AUDIO.contains(info.ext)||Media.VIDEO.contains(info.ext)))return 2;
        if(ext.equals("mp4")&&Media.VIDEO.contains(info.ext))return 3;
        if(ext.equals("nub")&&info.ext.equals("nu"))return 5;
        return -2;
    }
    File prepare(String ext,boolean confirm,Container.Progress watch)throws IOException{
        check();
        need(info!=null&&data!=null&&data.isFile(),"Select a file first.");
        int op=target(ext);
        need(op>=-1,"Unsupported conversion.");
        File out=new File(scratch,"result."+ext);
        if(op==-1){
            need(room()>=info.size+8192+info.size/32768,"Make space for the encoded file.");
            try(InputStream src=new BufferedInputStream(new FileInputStream(data));OutputStream dest=new BufferedOutputStream(new FileOutputStream(out))){
                Container.Info encoded=codec.encode(src,dest,info.original(),info.size,false,watch);
                need(encoded.hash.equals(info.hash),"Original changed.");
            }
            try(InputStream verify=new BufferedInputStream(new FileInputStream(out))){
                Container.Info checked=codec.decode(verify,null,ext,Container.LIMIT,watch);
                need(info.hash.equals(checked.hash),"Encoding check failed.");
            }
            return out;
        }
        int rule=decide(info.kind,op,true,true);
        need(rule==1||rule==2||rule==3&&confirm,"Confirm the program export before saving.");
        if(op==0)return data;
        if(op==1)Media.picture(data,out,ext);
        else if(op==2)Media.wav(data,out);
        else if(op==3)Media.mp4(data,out);
        else if(op==5){
            String source=read(new FileInputStream(data),2<<20);
            need(!source.startsWith("# @unit")&&!source.startsWith("# @asset"),"Use the desktop SDK to build an engine unit or resource.");
            byte[] compiled=vm.compile(source);
            try(FileOutputStream dst=new FileOutputStream(out)){dst.write(compiled);}
        }else throw new IOException("No export handler.");
        check();need(out.length()>0,"Export did not finish.");
        return out;
    }
    void save(Uri dest,File item,Container.Progress watch)throws IOException{
        content(dest);check();
        try(InputStream in=new BufferedInputStream(new FileInputStream(item));OutputStream out=resolver.openOutputStream(dest,"wt")){
            need(out!=null,"Android cannot write to this destination.");
            MessageDigestHolder r=transfer(in,out,item.length(),item.length(),watch);
            if(item.equals(data))need(r.hash.equals(info.hash),"Output checksum changed.");
            out.flush();
        }
    }
}
