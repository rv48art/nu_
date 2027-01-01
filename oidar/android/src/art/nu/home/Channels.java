// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.util.Xml;
import org.xmlpull.v1.XmlPullParser;
import java.net.*;
import java.nio.charset.StandardCharsets;
import javax.net.ssl.HttpsURLConnection;
import java.io.*;
import java.util.*;
import java.security.MessageDigest;

/** Reads metadata only. Never executes pages, fetches artwork from a feed,
 * forwards credentials or plays a nested entry during import. */
final class Channels {
    static final int CAP=2*1024*1024,LIMIT=500;
    static String id(String url){
        try{
            byte[] hash=MessageDigest.getInstance("SHA-256").digest(url.getBytes(StandardCharsets.UTF_8));
            StringBuilder key=new StringBuilder("channel-");
            for(byte b:hash)key.append(String.format(Locale.ROOT,"%02x",b&255));
            return key.toString();
        }catch(Exception e){throw new IllegalStateException(e);}
    }
    static boolean movie(String address,String type){
        String path=address.toLowerCase(Locale.ROOT).split("\\?",2)[0];
        return type.toLowerCase(Locale.ROOT).startsWith("video")||path.endsWith(".mp4")||path.endsWith(".m4v")||
               path.endsWith(".webm")||path.endsWith(".m3u8")||path.endsWith(".ts");
    }
    static String resolve(String url,String raw){
        if(raw==null||raw.isEmpty()||raw.length()>2048)return "";
        try{
            String result=URI.create(url).resolve(raw.trim()).toASCIIString();
            if(OidarRules.valid(result))return result;
        }catch(Exception ignored){}
        return "";
    }
    static String attr(XmlPullParser p,String key){
        String a=p.getAttributeValue(null,key);return a==null?"":a;
    }
    static String plain(String s){
        return OidarRules.clean(s.replaceAll("<[^>]{0,256}>"," "),150);
    }
    static long duration(String s){
        try{
            long t=0;String[] pieces=s.split(":");if(pieces.length>3)return 0;
            for(String part:pieces){
                int v=Integer.parseInt(part.trim());if(v<0||v>86400)return 0;
                t=t*60+v;
            }
            return t>604800?0:t;
        }catch(Exception ignored){return 0;}
    }
    static List<Recording> feed(Recording source,String body)throws Exception{
        List<Recording> out=new ArrayList<>();Set<String> seen=new HashSet<>();
        if(body.length()>CAP||body.indexOf('\0')>=0||body.contains("<!DOCTYPE")||body.contains("<!ENTITY"))throw new IOException("Unsupported feed");
        XmlPullParser xml=Xml.newPullParser();xml.setFeature(XmlPullParser.FEATURE_PROCESS_DOCDECL,false);xml.setInput(new StringReader(body));
        int item=-1,nodes=0;
        String title="",link="",type="",date="";
        long length=0;
        for(int event=xml.getEventType();event!=XmlPullParser.END_DOCUMENT;event=xml.next()){
            if(Thread.currentThread().isInterrupted()||++nodes>125000||xml.getDepth()>40)throw new IOException("Feed too complex");
            if(event==XmlPullParser.START_TAG){
                String field=xml.getName();
                if((field.equals("entry")||field.equals("item"))&&item<0){
                    title=link=type=date="";length=0;item=xml.getDepth();
                }else if(item>0&&xml.getDepth()==item+1){
                    if(field.equals("title"))title=plain(xml.nextText());
                    else if(field.equals("pubDate")||field.equals("published")||field.equals("updated"))date=OidarRules.clean(xml.nextText(),36);
                    else if(field.equals("duration"))length=duration(xml.nextText());
                    else if(field.equals("enclosure")||(field.equals("link")&&"enclosure".equals(attr(xml,"rel")))||
                        field.equals("content")&&!attr(xml,"url").isEmpty()){
                        String mime=attr(xml,"type");
                        if(mime.startsWith("image/")||mime.startsWith("text/"))continue;
                        String value=resolve(source.url,attr(xml,field.equals("link")?"href":"url"));
                        if(link.isEmpty()&&!value.isEmpty()){link=value;type=mime;}
                    }
                }
            }else if(event==XmlPullParser.END_TAG&&item>0&&xml.getDepth()==item&&
                   (xml.getName().equals("entry")||xml.getName().equals("item"))){
                item=-1;
                if(!link.isEmpty()&&seen.add(link)){
                    boolean video=movie(link,type);
                    out.add(new Recording(Recording.EPISODE,id(link),title.isEmpty()?"Episode "+(out.size()+1):title,
                        date.isEmpty()?source.title:source.title+"  ·  "+date,link,video,-1,length,""));
                    if(out.size()==LIMIT)break;
                }
            }
        }
        return out;
    }
    static void channel(List<Recording> out,Set<String> seen,Recording source,String address,String label,boolean television){
        if(out.size()>=LIMIT)return;
        String url=resolve(source.url,address);
        if(url.isEmpty()||!seen.add(url))return;
        boolean video=television||movie(url,"");
        out.add(new Recording(video?Recording.TV:Recording.STATION,id(url),label.isEmpty()?OidarRules.domain(url):plain(label),source.title,url,video,-1,0,""));
    }
    static List<Recording> playlist(Recording source,String body)throws IOException{
        if(body.length()>CAP||body.indexOf('\0')>=0)throw new IOException("Unexpected playlist data");
        List<Recording> out=new ArrayList<>();Set<String> seen=new HashSet<>();
        if(body.contains("#EXT-X-TARGETDURATION")||body.contains("#EXT-X-STREAM-INF")){
            channel(out,seen,source,source.url,source.title,true);return out;
        }
        String label="";boolean tv=false;
        Map<Integer,String> files=new TreeMap<>(),titles=new HashMap<>();
        boolean pls=body.trim().toLowerCase(Locale.ROOT).startsWith("[playlist]");
        try(BufferedReader in=new BufferedReader(new StringReader(body))){
            String line;int lines=0;
            while((line=in.readLine())!=null&&out.size()<LIMIT){
                if(++lines>20000||Thread.currentThread().isInterrupted())throw new IOException("Playlist too long");
                if(line.length()>4096){label="";tv=false;continue;}
                line=line.trim();if(line.isEmpty())continue;
                if(pls){
                    String[] kv=line.split("=",2);if(kv.length!=2)continue;
                    String key=kv[0].toLowerCase(Locale.ROOT);
                    if(!key.matches("(file|title)[0-9]{1,4}"))continue;
                    boolean file=key.startsWith("file");
                    (file?files:titles).put(Integer.parseInt(key.substring(file?4:5)),kv[1].trim());
                }else if(line.startsWith("#EXTINF:")){
                    int comma=line.indexOf(',');label=comma<0?"":line.substring(comma+1).trim();
                    tv=line.contains("tvg-");
                }else if(!line.startsWith("#")){
                    if(line.startsWith("https://")||line.startsWith("/"))channel(out,seen,source,line,label,tv);
                    label="";tv=false;
                }
            }
        }
        for(Map.Entry<Integer,String> file:files.entrySet()){
            if(file.getValue().startsWith("https://"))channel(out,seen,source,file.getValue(),titles.getOrDefault(file.getKey(),""),false);
        }
        return out;
    }
    static void publicName(String host)throws Exception{
        for(InetAddress addr:InetAddress.getAllByName(host)){
            byte[] v=addr.getAddress();
            if(addr.isAnyLocalAddress()||addr.isLoopbackAddress()||addr.isLinkLocalAddress()||addr.isSiteLocalAddress()||
               addr.isMulticastAddress()||(v.length==16&&(v[0]&254)==252)||
               (v.length==4&&(v[0]==0||(v[0]==100&&(v[1]&192)==64))))throw new IOException("Use a public media address");
        }
    }
    static List<Recording> load(Recording source)throws Exception{
        if(!source.collection()||!OidarRules.valid(source.url))throw new IOException("Choose a feed or a playlist");
        String url=source.url;
        for(int redirects=0;redirects<4;redirects++){
            if(Thread.currentThread().isInterrupted())throw new InterruptedIOException();
            URL target=new URL(url);publicName(target.getHost());
            HttpsURLConnection cn=(HttpsURLConnection)target.openConnection();
            cn.setInstanceFollowRedirects(false);cn.setUseCaches(false);
            cn.setConnectTimeout(7000);cn.setReadTimeout(10000);
            cn.setRequestProperty("Accept-Encoding","identity");
            cn.setRequestProperty("User-Agent","Oidar/0.1 (personal media reader)");
            try{
                int code=cn.getResponseCode();
                if(code==301||code==302||code==303||code==307||code==308){
                    url=resolve(url,cn.getHeaderField("Location"));
                    if(url.isEmpty())throw new IOException("Unsupported redirect");
                    continue;
                }
                if(code!=200||cn.getContentLengthLong()>CAP)throw new IOException("No collection available");
                String body=new String(OidarRules.read(cn.getInputStream(),CAP),StandardCharsets.UTF_8);
                if(body.startsWith("\ufeff"))body=body.substring(1);
                Recording base=source.change(source.kind,source.title,url);
                return source.kind==Recording.FEED?feed(base,body):playlist(base,body);
            }finally{cn.disconnect();}
        }
        throw new IOException("Too many redirects");
    }
}
