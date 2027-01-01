// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import java.io.*;
import java.util.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import static art.nu.guard.Catalog.need;

/** Bounded, non-generic reader for a verified Termux ClamAV package.
 * Only the three fixed library names can ever be written. Scripts and archive
 * paths never become commands, destination names, extraction roots or symlinks.
 */
final class LibraryPack {
    static final int M=Catalog.M;
    static String field(byte[] b,int at,int len)throws IOException{
        int end=at+len,stop=at;
        while(stop<end&&b[stop]!=0)stop++;
        for(int i=stop;i<end;i++)need(b[i]==0||b[i]==' ',"Invalid archive header");
        return new String(b,at,stop-at,StandardCharsets.US_ASCII).trim();
    }
    static int value(String text,int radix)throws IOException{
        need(text.matches(radix==8?"[0-7]{1,11}":"[0-9]{1,9}"),"Archive field format");
        long count=Long.parseLong(text,radix);need(count<=96*M,"Entry exceeds safety budget");return (int)count;
    }
    static void chunk(DataInputStream in,OutputStream out,MessageDigest sha,byte[] buf,int count)throws IOException{
        while(count>0){
            if(Thread.currentThread().isInterrupted())throw new InterruptedIOException();
            int size=Math.min(count,buf.length);
            in.readFully(buf,0,size);
            if(sha!=null)sha.update(buf,0,size);
            if(out!=null)out.write(buf,0,size);
            count-=size;
        }
    }
    static void payload(File deb,Catalog.Entry entry,File xz)throws Exception{
        need(deb.length()==entry.size&&Catalog.sha(deb).equals(entry.sha),"Engine package digest mismatch");
        try(DataInputStream in=new DataInputStream(new BufferedInputStream(new FileInputStream(deb)))){
            byte[] magic=new byte[8];in.readFully(magic);
            need(Arrays.equals(magic,"!<arch>\n".getBytes(StandardCharsets.US_ASCII)),"Bad package format");
            boolean found=false;byte[] buf=new byte[65536],h=new byte[60];
            for(int i=0;i<3;i++){
                in.readFully(h);
                String name=field(h,0,16).replaceFirst("/$","");
                need(h[58]==96&&h[59]=='\n',"Unsupported package member");
                int n=value(field(h,48,10),10);
                need(n>0&&n<=24*M,"Bad package size");
                if(i==0){
                    need(name.equals("debian-binary")&&n==4&&in.readInt()==0x322e300a,"Bad Debian header");
                }else if(i==1){
                    need(name.equals("control.tar.xz")&&n<=M,"Unexpected control archive");
                    chunk(in,null,null,buf,n);
                }else{
                    need(name.equals("data.tar.xz")&&n>=M&&xz.createNewFile(),"Unsupported engine encoding");
                    try(FileOutputStream file=new FileOutputStream(xz)){
                        chunk(in,file,null,buf,n);
                        file.getFD().sync();
                    }
                    found=true;
                }
                if(n%2!=0)need(in.read()=='\n',"Invalid package alignment");
            }
            need(found&&in.read()==-1,"Unexpected package members");
        }
    }
    static boolean zero(byte[] h){
        for(byte v:h)if(v!=0)return false;return true;
    }
    static void elf(byte[] header,String arch)throws IOException{
        int machine=(header[18]&255)|((header[19]&255)<<8);
        need(header[0]==127&&header[1]=='E'&&header[2]=='L'&&header[3]=='F'&&header[4]==2&&header[5]==1&&
            header[6]==1&&header[16]==3&&header[17]==0&&machine==(Catalog.abi(arch)==0?183:62),"Incompatible native scanner");
    }
    /** In compare mode, rederive a complete set of digests from the signed archive. */
    static SortedMap<String,String> unpack(InputStream source,String arch,File folder,boolean compare)throws Exception{
        DataInputStream in=new DataInputStream(new BufferedInputStream(source,65536));
        byte[] h=new byte[512],buf=new byte[65536],header=new byte[64];
        SortedMap<String,String> sum=new TreeMap<>();
        long all=0;boolean done=false;
        for(int i=0;i<512;i++){
            in.readFully(h);all+=512;
            if(zero(h)){
                in.readFully(h);need(zero(h),"Missing archive terminator");
                int tail=0,c;
                while((c=in.read())!=-1){need(c==0&&++tail<=M,"Unexpected trailing data");}
                done=true;break;
            }
            int check=0;
            for(int p=0;p<512;p++)check+=p>=148&&p<156?32:(h[p]&255);
            need(check==value(field(h,148,8),8)&&"ustar".equals(field(h,257,6)),"Corrupt engine header");
            int n=value(field(h,124,12),8),pad=(512-n%512)%512;
            all+=n+pad;need(all<=96*M,"Expanded engine exceeds safety limit");
            String path=field(h,0,100);
            need(field(h,345,155).isEmpty()&&(h[156]=='0'||h[156]=='5'||h[156]=='2'),"Unsupported package variant");
            String lib=null;
            for(String key:Catalog.LIBS)if(path.equals("./data/data/com.termux/files/usr/lib/"+key))lib=key;
            if(lib==null){chunk(in,null,null,buf,n+pad);continue;}
            need(!sum.containsKey(lib)&&h[156]=='0'&&n>=4096&&n<=36*M,"Duplicate or invalid engine library");
            File dest=new File(folder,lib);
            need(dest.equals(dest.getCanonicalFile()),"Unexpected engine path");
            MessageDigest digest=MessageDigest.getInstance("SHA-256");
            in.readFully(header);elf(header,arch);digest.update(header);
            if(compare){
                chunk(in,null,digest,buf,n-header.length);
                need(dest.isFile()&&dest.length()==n,"Installed scanner is incomplete");
            }else{
                need(dest.createNewFile(),"Unexpected existing scanner file");
                try(FileOutputStream out=new FileOutputStream(dest)){
                    need(dest.setReadOnly(),"Cannot protect scanner library");
                    out.write(header);
                    chunk(in,out,digest,buf,n-header.length);
                    out.getFD().sync();
                }
            }
            String hex=Catalog.hex(digest.digest());
            need(hex.equals(Catalog.sha(dest)),"Engine library checksum mismatch");
            sum.put(lib,hex);
            chunk(in,null,null,buf,pad);
        }
        String[] files=folder.list();
        need(done&&sum.size()==Catalog.LIBS.length&&files!=null&&files.length==sum.size(),"Incomplete engine or unexpected files");
        return sum;
    }
}
