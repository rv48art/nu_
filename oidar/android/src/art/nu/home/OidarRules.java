// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.util.*;
import java.net.*;
import java.io.*;

/** Single bridge to the signed Oidar.nu player. No downloaded executable input. */
final class OidarRules {
    private final Machine vm;
    final String[] titles;
    OidarRules(byte[] code){
        vm=new Machine(code);
        List<Object> out=event(0);titles=out.toArray(new String[0]);
        if(titles.length!=10)throw new IllegalArgumentException("Invalid media menu");
    }
    synchronized List<Object> event(Object... values){return new ArrayList<>(vm.event(values));}
    int value(Object... values){return ((Number)event(values).get(0)).intValue();}
    String name(Object... values){return (String)event(values).get(0);}
    int next(int n,int pos,int direction,int repeat,boolean shuffle,int sample){
        return value(1,n,pos,direction,repeat,shuffle?1:0,sample);
    }
    int seek(int now,int length,int by){return value(2,now,length,by);}
    int bookmark(int now,int length,boolean live){return value(3,now,length,live?1:0);}
    int ident(boolean on,int finished,int station,int messages){return value(4,on?1:0,finished,station,messages);}
    String source(int kind,String title,String address,int count,boolean updating){
        return name(5,kind,title.length(),valid(address)?1:0,address.length(),count,updating?1:0,clean(title,80).equals(title)?0:1);
    }
    String action(int phase,int what,boolean selected){return name(6,phase,what,selected?1:0);}
    int fraction(int now,int length,boolean live){return value(7,now,length,live?1:0);}
    int skip(boolean video,boolean podcast,boolean known,boolean forward){
        List<Object> fields=event(9,video?1:0,podcast?1:0,known?1:0);
        return (forward?1:-1)*((Number)fields.get(forward?2:1)).intValue();
    }
    static String clean(String s,int size){
        if(s==null)return "";
        String text=s.replaceAll("[\\p{Cntrl}\\p{Cf}\\s\\p{Z}]+"," ").trim();
        if(text.codePointCount(0,text.length())>size)text=text.substring(0,text.offsetByCodePoints(0,size));
        return text;
    }
    static boolean valid(String text){
        if(text==null||text.length()<10||text.length()>2048||!text.startsWith("https://")||
           text.matches("(?is).*(?:%00|%0a|%0d|%5c|[\\p{C}\\p{Z}\\\\]).*"))return false;
        try{
            URI u=new URI(text);
            String host=u.getHost();
            if(host==null||u.getRawUserInfo()!=null||u.getRawFragment()!=null||u.isOpaque()||host.length()>253)return false;
            if(u.getPort()==0||u.getPort()>65535||!(host+(u.getPort()<0?"":":"+u.getPort())).equalsIgnoreCase(u.getRawAuthority()))return false;
            String h=host.toLowerCase(Locale.ROOT);
            if(!h.matches("[a-z0-9][a-z0-9-]{0,62}(?:\\.[a-z0-9][a-z0-9-]{0,62})*\\.[a-z]{2,36}"))return false;
            return !h.contains("xn--")&&!h.matches(".*\\.(?:localhost|local|internal|home|lan|test|invalid|onion|intranet)");
        }catch(Exception e){return false;}
    }
    static String domain(String address){
        try{return valid(address)?URI.create(address).getHost():"";}catch(RuntimeException e){return "";}
    }
    static String clock(long seconds){
        seconds=Math.max(0,seconds);
        if(seconds<3600)return String.format(Locale.ROOT,"%d:%02d",seconds/60,seconds%60);
        return String.format(Locale.ROOT,"%d:%02d:%02d",seconds/3600,seconds/60%60,seconds%60);
    }
    static byte[] read(InputStream source,int cap)throws IOException{
        try(InputStream in=source;ByteArrayOutputStream bytes=new ByteArrayOutputStream()){
            int n;byte[] b=new byte[16384];
            while((n=in.read(b))!=-1){
                if(n+bytes.size()>cap||Thread.currentThread().isInterrupted())throw new IOException("Media limit reached");
                bytes.write(b,0,n);
            }
            return bytes.toByteArray();
        }
    }
}
