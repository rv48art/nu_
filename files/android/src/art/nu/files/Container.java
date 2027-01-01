// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import java.io.*;
import java.nio.*;
import java.nio.charset.*;
import java.security.*;
import java.text.Normalizer;
import java.util.*;
import java.util.zip.*;

/** nu_ Files, format 1. All lengths are validated before allocation.
 * Callers decode into private temporary storage. A failed decode is discarded. */
public final class Container {
    static final byte[] MAGIC={'n','u','_','F',13,10,26,1};
    static final int CHUNK=262144, PROGRAM=4;
    public static final long LIMIT=8L<<30;
    public final Map<String,Integer> kind=new HashMap<>();
    public final String[] type=new String[6],label=new String[6];

    public Container(InputStream table)throws IOException{
        try(BufferedReader r=new BufferedReader(new InputStreamReader(table,StandardCharsets.UTF_8))){
            for(String s;(s=r.readLine())!=null;){
                String[] row=s.split("\t");
                need(row.length==4,"Invalid type table.");
                int k=Integer.parseInt(row[0]);
                need(k>=1&&k<=5&&type[k]==null,"Duplicate file type.");
                type[k]=row[1]; label[k]=row[2];
                for(String e:row[3].split(" "))need(e.matches("[a-z0-9]{1,16}")&&kind.put(e,k)==null,"Invalid type entry.");
            }
        }
        for(int i=1;i<=5;i++)need(type[i]!=null,"Missing file type.");
    }
    public static final class Info{
        public final int kind;
        public final String title,ext,type,label,hash;
        public final long size;
        Info(int k,String t,String e,long s,String h,Container c){
            kind=k;title=t;ext=e;size=s;hash=h;type=c.type[k];label=c.label[k];
        }
        public String original(){return title+"."+ext;}
        public String encoded(){return title+"."+type;}
    }
    public interface Progress{void update(long done,long size)throws IOException;}
    private static void tick(Progress p,long done,long size)throws IOException{
        if(Thread.currentThread().isInterrupted())throw new InterruptedIOException("Cancelled.");
        if(p!=null)p.update(done,size);
    }
    public static void need(boolean ok,String message)throws IOException{if(!ok)throw new IOException(message);}
    public static String ext(String name){
        int i=name.lastIndexOf('.');
        return i<0?"":name.substring(i+1).toLowerCase(Locale.ROOT);
    }
    public boolean encoded(String ext){
        for(int i=1;i<=5;i++)if(type[i].equals(ext))return true;
        return false;
    }
    public static String safe(String title){
        title=Normalizer.normalize(title,Normalizer.Form.NFC);
        title=title.replaceAll("[^\\p{L}\\p{M}\\p{N} _()+,\\[\\]&'\\-]","_").trim();
        if(title.codePointCount(0,title.length())>96)title=title.substring(0,title.offsetByCodePoints(0,96));
        while(title.getBytes(StandardCharsets.UTF_8).length>200)title=title.substring(0,title.offsetByCodePoints(title.length(),-1));
        title=title.trim();
        return title.isEmpty()||title.matches("(?i:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])")?"Untitled":title;
    }
    public Info describe(String name,long size,boolean binary)throws IOException{
        need(size>=0&&size<=LIMIT,"Maximum file size is 8 GiB.");
        name=name.substring(Math.max(name.lastIndexOf('/'),name.lastIndexOf('\\'))+1);
        String e=ext(name);
        need(!encoded(e),"Choose Open to inspect a nu_ file.");
        if(!kind.containsKey(e)){
            need(binary,"Unknown extension. Choose binary import to restore it as .bin.");
            e="bin";
        }
        int i=name.lastIndexOf('.');
        return new Info(kind.get(e),safe(i<0?name:name.substring(0,i)),e,size,"",this);
    }
    public static MessageDigest sha(){
        try{return MessageDigest.getInstance("SHA-256");}
        catch(NoSuchAlgorithmException e){throw new AssertionError(e);}
    }
    static String hex(byte[] bytes){
        StringBuilder s=new StringBuilder(bytes.length*2);
        for(byte b:bytes)s.append(Character.forDigit((b&255)>>>4,16)).append(Character.forDigit(b&15,16));
        return s.toString();
    }
    private static byte[] read(DataInputStream d,int n)throws IOException{byte[] b=new byte[n];d.readFully(b);return b;}
    public Info encode(InputStream source,OutputStream dest,String name,long size,boolean binary,Progress progress)throws IOException{
        Info info=describe(name,size,binary);
        byte[] title=info.title.getBytes(StandardCharsets.UTF_8),ext=info.ext.getBytes(StandardCharsets.US_ASCII);
        MessageDigest sha=sha(),content=sha();
        DataOutputStream d=new DataOutputStream(new DigestOutputStream(dest,sha));
        DataInputStream src=new DataInputStream(source);
        d.write(MAGIC);d.writeByte(info.kind);d.writeByte(0);d.writeByte(ext.length);d.writeByte(0);
        d.writeShort(title.length);d.writeShort(18);d.writeLong(size);d.write(ext);d.write(title);
        byte[] raw=new byte[CHUNK],packed=new byte[CHUNK];
        long done=0;
        tick(progress,0,size);
        Deflater zip=new Deflater(3);
        try{
            while(done<size){
                int n=(int)Math.min(CHUNK,size-done);
                src.readFully(raw,0,n);
                content.update(raw,0,n);
                zip.reset();zip.setInput(raw,0,n);zip.finish();
                int count=zip.deflate(packed,0,n);
                boolean use=zip.finished()&&count>0&&count<n;
                d.writeByte(use?1:0);d.writeInt(use?count:n);d.write(use?packed:raw,0,use?count:n);
                done+=n;
                tick(progress,done,size);
            }
        }finally{zip.end();}
        need(src.read()==-1,"File changed while reading.");
        byte[] hash=content.digest();d.write(hash);d.flush();
        dest.write(sha.digest());dest.flush();
        return new Info(info.kind,info.title,info.ext,info.size,hex(hash),this);
    }
    public Info decode(InputStream source,OutputStream dest,String suffix,long limit,Progress progress)throws IOException{
        try{return decodeChecked(source,dest,suffix,limit,progress);}
        catch(EOFException end){throw new IOException("Incomplete nu_ file.",end);}
    }
    private Info decodeChecked(InputStream source,OutputStream dest,String suffix,long limit,Progress progress)throws IOException{
        MessageDigest sha=sha(),content=sha();
        DigestInputStream input=new DigestInputStream(source,sha);
        DataInputStream d=new DataInputStream(input);
        need(Arrays.equals(MAGIC,read(d,8)),"Unknown nu_ file version.");
        int k=d.readUnsignedByte(),flags=d.readUnsignedByte(),el=d.readUnsignedByte(),reserved=d.readUnsignedByte();
        int tl=d.readUnsignedShort(),bits=d.readUnsignedShort();
        long size=d.readLong();
        need(k>=1&&k<=5&&flags==0&&reserved==0&&bits==18,"Unsupported nu_ file.");
        need(size>=0&&size<=LIMIT&&size<=limit&&el>=1&&el<=16&&tl>=1&&tl<=200,"Check file size and free space.");
        String e=new String(read(d,el),StandardCharsets.US_ASCII);
        String t=StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(read(d,tl))).toString();
        need(Integer.valueOf(k).equals(kind.get(e))&&safe(t).equals(t),"Invalid file name or type.");
        need(suffix==null||type[k].equalsIgnoreCase(suffix),"The name and nu_ type disagree.");
        tick(progress,0,size);
        byte[] block=new byte[CHUNK],raw=new byte[CHUNK+1];
        long done=0;
        Inflater zip=new Inflater();
        try{
            while(done<size){
                int expected=(int)Math.min(CHUNK,size-done),mode=d.readUnsignedByte(),n=d.readInt();
                if(mode==0&&n==expected)d.readFully(raw,0,n);
                else if(mode==1&&n>0&&n<expected){
                    d.readFully(block,0,n);
                    zip.reset();zip.setInput(block,0,n);
                    int got=0;
                    while(got<=expected&&!zip.finished()){
                        int more=zip.inflate(raw,got,expected+1-got);
                        if(more==0)break;
                        got+=more;
                    }
                    need(got==expected&&zip.finished()&&zip.getRemaining()==0,"Invalid compressed block.");
                }else throw new IOException("Invalid nu_ block.");
                content.update(raw,0,expected);
                if(dest!=null)dest.write(raw,0,expected);
                done+=expected;
                tick(progress,done,size);
            }
        }catch(DataFormatException e1){throw new IOException("Damaged nu_ block.",e1);}
        finally{zip.end();}
        byte[] hash=content.digest();
        need(MessageDigest.isEqual(read(d,32),hash),"Content checksum failed.");
        input.on(false);
        need(MessageDigest.isEqual(read(d,32),sha.digest())&&d.read()==-1,"File checksum failed.");
        if(dest!=null)dest.flush();
        return new Info(k,t,e,size,hex(hash),this);
    }
}
