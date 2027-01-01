// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import android.util.Xml;
import org.xmlpull.v1.XmlPullParser;
import java.io.*;
import java.util.*;
import java.util.zip.*;
import java.nio.*;
import java.nio.charset.*;
import static art.nu.files.Container.need;

/** Bounded, read-only views. Markup, links, macros and scripts remain inert. */
final class Read {
    static final int LIMIT=2<<20, LIST=1500, PAGE=6000;
    static final Set<String> OFFICE=set("docx xlsx pptx odt ods odp epub");
    static final Set<String> ZIP=set("zip apk aab apks jar msix");
    static final Set<String> TEXT=set("nu py js mjs cjs html htm css c h cpp hpp java kt kts cs gd gdshader ts tsx jsx rs swift lua ps1 sh bat cmd godot tscn txt md csv tsv toml yaml yml json xml svg gltf obj tres sfz vtt srt webmanifest xhtml tex ini cfg conf log rst ndjson jsonl diff patch properties ipynb plist mdx markdown sql php rb dart go gradle scala bash zsh fish vb vbs smali csproj gdshaderinc");
    static Set<String> set(String values){return new HashSet<>(Arrays.asList(values.split(" ")));}
    final String type,body;
    final boolean binary;
    Read(String t,String s,boolean b){type=t;body=s;binary=b;}
    int pages(){
        return Math.max(1,(body.length()+PAGE-1)/PAGE);
    }
    int at(int index){
        int pos=Math.max(0,Math.min(index*PAGE,body.length()));
        return pos>0&&pos<body.length()&&Character.isLowSurrogate(body.charAt(pos))?pos-1:pos;
    }
    String page(int index){return body.substring(at(index),at(index+1));}
    static String clean(String s){
        return s.replaceAll("[\\p{Cf}\\p{Cc}&&[^\\n\\r\\t]]","\uFFFD").replace("\r\n","\n");
    }
    static byte[] read(InputStream src,int n)throws IOException{
        ByteArrayOutputStream data=new ByteArrayOutputStream();
        byte[] piece=new byte[32768];
        while(data.size()<n){
            int got=src.read(piece,0,Math.min(n-data.size(),piece.length));
            if(got<0)break;if(got==0)throw new IOException("Cannot read data.");
            data.write(piece,0,got);
        }
        return data.toByteArray();
    }
    static Read open(File f,String ext)throws Exception{
        if(OFFICE.contains(ext)||ZIP.contains(ext)){
            try{return archive(f,ext);}
            catch(Exception e){return new Read("Archive preview unavailable",hex(f,0),true);}
        }
        try(InputStream input=new BufferedInputStream(new FileInputStream(f))){
            byte[] data=read(input,TEXT.contains(ext)?LIMIT:8192);
            boolean utf16=data.length>=2&&((data[0]==-1&&data[1]==-2)||(data[0]==-2&&data[1]==-1));
            String s;
            if(utf16)s=new String(data,StandardCharsets.UTF_16);
            else{
                try{s=StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(data)).toString();}
                catch(CharacterCodingException error){
                    if(!TEXT.contains(ext))return new Read("Hex view",hex(f,0),true);
                    s=new String(data,StandardCharsets.UTF_8);
                }
            }
            if(s.indexOf('\0')>=0)return new Read("Hex view",hex(f,0),true);
            if(!TEXT.contains(ext)&&f.length()>data.length){
                try(InputStream retry=new BufferedInputStream(new FileInputStream(f))){
                    data=read(retry,LIMIT);s=new String(data,utf16?StandardCharsets.UTF_16:StandardCharsets.UTF_8);
                }
                if(s.indexOf('\0')>=0)return new Read("Hex view",hex(f,0),true);
            }
            if(s.startsWith("\ufeff"))s=s.substring(1);
            return new Read(utf16?"UTF-16 text":"Text",clean(s)+(f.length()>data.length?"\n\n[First 2 MiB shown]":""),false);
        }
    }
    static String hex(File file,int page)throws IOException{
        byte[] b=new byte[512];int length;
        try(RandomAccessFile r=new RandomAccessFile(file,"r")){
            r.seek(512L*page);length=r.read(b);
        }
        StringBuilder text=new StringBuilder();String digits="0123456789ABCDEF";
        for(int i=0;i<length;i+=8){
            text.append(String.format(Locale.ROOT,"%08X  ",512L*page+i));
            for(int j=i;j<Math.min(i+8,length);j++){
                int v=b[j]&255;text.append(digits.charAt(v>>>4)).append(digits.charAt(v&15)).append(' ');
            }
            text.append('\n');
        }
        return text.toString();
    }
    static boolean content(String name,String ext){
        if(ext.equals("docx"))return "word/document.xml".equals(name);
        if(ext.equals("xlsx"))return name.equals("xl/sharedStrings.xml")||name.matches("xl/worksheets/sheet[0-9]{1,6}\\.xml");
        if(ext.equals("pptx"))return name.matches("ppt/slides/slide[0-9]{1,6}\\.xml");
        if(ext.equals("epub"))return name.endsWith(".xhtml")||name.endsWith(".html");
        return "content.xml".equals(name);
    }
    static Read archive(File file,String ext)throws Exception{
        if(file.length()>(256L<<20))return new Read("Large archive · hex view",hex(file,0),true);
        boolean office=OFFICE.contains(ext);
        StringBuilder listing=new StringBuilder(),text=new StringBuilder();
        try(ZipFile zip=new ZipFile(file)){
            int budget=4<<20,count=0;
            Enumeration<? extends ZipEntry> it=zip.entries();
            while(it.hasMoreElements()&&listing.length()<LIMIT&&text.length()<LIMIT){
                if(++count>LIST){listing.append("\n[First 1,500 entries]");break;}
                ZipEntry entry=it.nextElement();
                String name=entry.getName();
                if(name.length()>500)continue;
                listing.append(clean(name)).append('\n');
                if(!office||!content(name,ext)||entry.getSize()<=0||entry.getSize()>budget)continue;
                try(InputStream input=zip.getInputStream(entry)){
                    byte[] data=read(input,budget+1);
                    budget-=data.length;if(budget<0)break;
                    String xml=new String(data,StandardCharsets.UTF_8);
                    if(xml.contains("<!DOCTYPE")||xml.contains("<!ENTITY"))continue;
                    XmlPullParser parser=Xml.newPullParser();
                    parser.setFeature(XmlPullParser.FEATURE_PROCESS_DOCDECL,false);
                    parser.setInput(new StringReader(xml));
                    for(int e=parser.getEventType();e!=XmlPullParser.END_DOCUMENT;e=parser.next()){
                        need(parser.getDepth()<=128,"Document nested too deeply.");
                        if(e==XmlPullParser.TEXT){
                            String word=parser.getText().trim();
                            if(!word.isEmpty())text.append(word).append(' ');
                        }else if(e==XmlPullParser.END_TAG&&
                            ("p".equals(parser.getName())||"row".equals(parser.getName())||"si".equals(parser.getName())||"br".equals(parser.getName())))text.append('\n');
                        if(text.length()>LIMIT)break;
                    }
                    text.append('\n');
                }catch(Exception unsupported){/* Keep the archive list available. */}
            }
            if(text.length()!=0)return new Read("Document text · preview",clean(text.toString()),false);
            return new Read("Archive · "+zip.size()+" entries",listing.toString(),false);
        }
    }
}
