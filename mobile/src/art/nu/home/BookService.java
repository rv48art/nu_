// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.Service;
import android.content.Intent;
import android.graphics.pdf.PdfRenderer;
import android.os.*;
import android.util.Xml;
import org.xmlpull.v1.XmlPullParser;
import java.io.*;
import java.net.URI;
import java.nio.*;
import java.nio.charset.*;
import java.util.*;
import java.util.zip.*;

/** Runs under a separate isolated UID without internet or access to the
 * launcher's files. Input is a read-only FD. Output is a bounded text stream. */
public final class BookService extends Service {
    static final int READ=IBinder.FIRST_CALL_TRANSACTION;
    static final String PROTOCOL="art.nu.home.Book.1";
    static final int FILE_LIMIT=32*1024*1024;
    private final Binder binder=new Binder(){
        @Override protected boolean onTransact(int code,Parcel data,Parcel reply,int flags)throws RemoteException{
            if(code!=READ)return super.onTransact(code,data,reply,flags);
            data.enforceInterface(PROTOCOL);
            ParcelFileDescriptor file=data.readFileDescriptor(),pipe=data.readFileDescriptor();
            if(file==null||pipe==null){close(file);close(pipe);return true;}
            try(DataOutputStream out=new DataOutputStream(new BufferedOutputStream(new ParcelFileDescriptor.AutoCloseOutputStream(pipe)))){
                Digests.Book result;
                String error="Unsupported document. Choose UTF text, EPUB or a text PDF.";
                try{result=parse(file);}
                catch(UnsupportedOperationException unsupported){error="Text PDFs need Android 15 or later. Try EPUB or plain text.";result=null;}
                catch(SecurityException protectedFile){error="Cannot open a protected or encrypted book.";result=null;}
                catch(Exception|OutOfMemoryError|StackOverflowError e){result=null;}
                if(result==null||result.count==0){
                    out.writeInt(0);out.writeUTF(result==null?error:"No readable text. Scanned pages need OCR.");
                }else{out.writeInt(1);result.write(out);}
            }catch(IOException ignored){}
            finally{close(file);close(pipe);}
            return true;
        }
    };
    public IBinder onBind(Intent intent){return binder;}
    static void close(Closeable c){if(c!=null)try{c.close();}catch(IOException ignored){}}
    static void check(boolean condition)throws IOException{if(!condition)throw new IOException("Book limit");}
    static Digests.Book parse(ParcelFileDescriptor file)throws Exception{
        long n=file.getStatSize();check(n>0&&n<=FILE_LIMIT);
        try(FileInputStream in=new ParcelFileDescriptor.AutoCloseInputStream(file)){
            byte[] leading=new byte[6];int r=in.read(leading);in.getChannel().position(0);
            check(r>0);
            if(r>=5&&leading[0]=='%'&&leading[1]=='P'&&leading[2]=='D'&&leading[3]=='F'&&leading[4]=='-'){
                if(Build.VERSION.SDK_INT<35)throw new UnsupportedOperationException();
                return Pdf.extract(ParcelFileDescriptor.dup(in.getFD()));
            }
            if(r>=2&&leading[0]=='P'&&leading[1]=='K')return epub(in);
            Digests.Book b=new Digests.Book();check(n<=8L*1024*1024);
            byte[] text=new byte[(int)n];new DataInputStream(in).readFully(text);
            String plain=decode(text);check(plain.indexOf(0)<0);
            b.add("Text",plain);return b;
        }
    }
    static String decode(byte[] bytes)throws Exception{
        boolean wide=bytes.length>=2&&((bytes[0]==-1&&bytes[1]==-2)||(bytes[0]==-2&&bytes[1]==-1));
        Charset cs=wide?StandardCharsets.UTF_16:StandardCharsets.UTF_8;
        String s=cs.newDecoder().onMalformedInput(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes)).toString();
        return s.startsWith("\ufeff")?s.substring(1):s;
    }
    static final class Pdf {
        static Digests.Book extract(ParcelFileDescriptor fd)throws Exception{
            Digests.Book b=new Digests.Book();
            try(PdfRenderer pdf=new PdfRenderer(fd)){
                int pages=pdf.getPageCount();
                for(int i=0;i<Math.min(pages,800)&&!b.clipped;i++){
                    try(PdfRenderer.Page page=pdf.openPage(i)){
                        StringBuilder text=new StringBuilder();
                        for(android.graphics.pdf.content.PdfPageTextContent block:page.getTextContents()){
                            String value=block.getText();
                            if(value==null)continue;
                            check(text.length()+value.length()<=Digests.MAX_ENTRY);
                            text.append(value).append(' ');
                        }
                        b.add("Page "+(i+1),text.toString());
                    }
                }
                if(pages>800)b.clipped=true;
            }finally{close(fd);}
            return b;
        }
    }
    static XmlPullParser xml(String raw)throws Exception{
        check(!raw.contains("<!ENTITY")&&!raw.contains("<!DOCTYPE " + "html ["));
        XmlPullParser p=Xml.newPullParser();
        p.setFeature(XmlPullParser.FEATURE_PROCESS_DOCDECL,false);
        p.setInput(new StringReader(raw.replace("&nbsp;"," ")));
        return p;
    }
    static String text(String raw)throws Exception{
        XmlPullParser p=xml(raw);int event,hide=0,total=0;
        StringBuilder out=new StringBuilder();
        while((event=p.next())!=XmlPullParser.END_DOCUMENT){
            check(++total<250000&&p.getDepth()<128);
            if(event==XmlPullParser.START_TAG||event==XmlPullParser.END_TAG){
                String t=p.getName().toLowerCase(Locale.ROOT);
                if(t.equals("head")||t.equals("script")||t.equals("style")||t.equals("svg")||t.equals("nav")||t.equals("noscript"))
                    hide+=event==XmlPullParser.START_TAG?1:-1;
                if(t.equals("p")||t.equals("div")||t.equals("br")||t.equals("li")||t.equals("section")||t.matches("h[1-6]"))out.append(' ');
            }else if(event==XmlPullParser.TEXT&&hide==0)out.append(p.getText());
            check(out.length()<=Digests.CAP);
        }
        return Digests.clean(out.toString());
    }
    static String fileName(String name)throws IOException{
        check(!name.isEmpty()&&name.length()<=650&&!name.startsWith("/")&&!name.contains("\\")&&!name.contains(":")&&!name.contains("\0"));
        for(String part:name.split("/"))check(!part.equals("..")&&!part.equals("."));
        return name;
    }
    static Digests.Book epub(InputStream stream)throws Exception{
        // Never extract files. Inspect only local XML and XHTML in memory.
        Set<String> names=new HashSet<>();
        HashMap<String,String> docs=new HashMap<>(),packages=new HashMap<>();
        String container=null;int total=0,expanded=0,chars=0;
        try(ZipInputStream z=new ZipInputStream(new BufferedInputStream(stream))){
            ZipEntry e;byte[] chunk=new byte[16384];
            while((e=z.getNextEntry())!=null){
                check(++total<=3500);
                String name=fileName(e.getName());check(names.add(name));
                String lower=name.toLowerCase(Locale.ROOT);
                boolean xml=name.equals("META-INF/container.xml")||lower.endsWith(".opf");
                boolean html=lower.endsWith(".xhtml")||lower.endsWith(".html")||lower.endsWith(".htm");
                ByteArrayOutputStream data=(html||xml)?new ByteArrayOutputStream():null;
                int n;
                while((n=z.read(chunk))!=-1){
                    expanded+=n;check(expanded<=64*1024*1024);
                    if(data!=null){check(data.size()+n<=3*1024*1024);data.write(chunk,0,n);}
                }
                if(data==null)continue;
                String raw=decode(data.toByteArray());
                String value=html?text(raw):raw;
                chars+=value.length();check(chars<6500000);
                if(html)docs.put(name,value);
                else if(name.equals("META-INF/container.xml"))container=value;
                else packages.put(name,value);
            }
        }
        check(container!=null);
        XmlPullParser p=xml(container);int event;
        String root=null;
        while((event=p.next())!=XmlPullParser.END_DOCUMENT){
            check(p.getDepth()<60);
            if(event==XmlPullParser.START_TAG&&p.getName().equals("rootfile")){
                root=fileName(p.getAttributeValue(null,"full-path"));break;
            }
        }
        check(root!=null&&packages.containsKey(root));
        URI base=new URI(null,null,"/"+root,null);
        Map<String,String> index=new HashMap<>();List<String> order=new ArrayList<>();
        p=xml(packages.get(root));
        while((event=p.next())!=XmlPullParser.END_DOCUMENT){
            check(p.getDepth()<128);
            if(event!=XmlPullParser.START_TAG)continue;
            String name=p.getName();
            if(name.equals("item")){
                String id=p.getAttributeValue(null,"id"),link=p.getAttributeValue(null,"href");
                if(id==null||link==null)continue;
                check(index.size()<5000&&link.length()<1024);
                URI item=base.resolve(link.replace(" ","%20")).normalize();
                if(item.getScheme()!=null||item.getAuthority()!=null||item.getPath()==null||!item.getPath().startsWith("/"))continue;
                index.put(id,fileName(item.getPath().substring(1)));
            }else if(name.equals("itemref")){
                if("no".equals(p.getAttributeValue(null,"linear")))continue;
                check(order.size()<1800);order.add(p.getAttributeValue(null,"idref"));
            }
        }
        Digests.Book book=new Digests.Book();int num=0;
        for(String key:order){
            String value=docs.get(index.get(key));num++;
            if(value==null)book.skipped++;
            else book.add("Section "+num,value);
            if(book.clipped)break;
        }
        return book;
    }
}
