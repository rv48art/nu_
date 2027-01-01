// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

public final class OidarTest {
    static int checks;
    static void same(Object value,Object expected){
        if(!expected.equals(value))throw new AssertionError(value+" vs "+expected);
        checks++;
    }
    public static void main(String[] args)throws Exception{
        Nu compiler=new Nu(new FileInputStream("mobile/assets/tokens.txt"));
        String text=new String(Files.readAllBytes(Paths.get("oidar/nu/Oidar.nu")),StandardCharsets.UTF_8);
        byte[] binary=compiler.compile(text);
        same(Arrays.equals(binary,compiler.compile(compiler.notation(text,true))),true);
        OidarRules rules=new OidarRules(binary);
        same(String.join("/",rules.titles),"Listen/Library/Radio/Podcasts/TV/Audio or video/Web radio/Podcast feed/TV channel/Playlist");
        for(int n:new int[]{1,2,3,7,23,56,200,787,1000}){
            for(int i=0;i<n;i++){
                for(int repeat=0;repeat<3;repeat++){
                    same(rules.next(n,i,-1,repeat,false,0),(i+n-1)%n);
                    same(rules.next(n,i,1,repeat,false,0),(i+1)%n);
                    same(rules.next(n,i,0,repeat,false,0),repeat==2?i:i<n-1?i+1:repeat==1?0:-1);
                    int next=rules.next(n,i,1,repeat,true,13*(i+67));
                    same(next>=0&&next<n&&(n==1||i!=next),true);
                }
            }
        }
        same(rules.next(0,0,0,0,false,9),-1);
        same(rules.next(4,-1,1,0,false,9),-1);
        same(rules.next(4,4,0,0,false,9),-1);
        for(int k=0;k<23;k++){
            for(int played=0;played<80;played++){
                int mark=rules.ident(true,played,k,6);
                same(mark,played==0||played%5!=0?-1:(played/5-1)%6);
                same(rules.ident(false,played,k,6),-1);
            }
        }
        for(int n:new int[]{0,4000,10000,16000,60000,3600000,2147483647}){
            for(int at:new int[]{0,3999,4000,9000,500000,2147483646}){
                same(rules.seek(at,n,30000),n<=0?-1:(int)Math.min(n-1L,at+30000L));
                same(rules.seek(at,n,-10000),n<=0?-1:Math.max(0,Math.min(n-1,at-10000)));
                same(rules.fraction(at,n,true),-1);
                same(rules.fraction(at,n,false),n==0?-1:(int)(Math.min(n,at)*1000L/n));
                same(rules.bookmark(at,n,true),0);
                same(rules.bookmark(at,n,false),at>=4000&&n-at>10000?at:0);
            }
        }
        same(rules.source(2,"","https://example.org/podcast.xml",199,false),"feed");
        same(rules.source(1,"Waves","https://example.org:8443/music.mp3?rate=96",199,false),"stream");
        same(rules.source(3,"Screen","https://example.org/live/channel.m3u8",0,false),"stream");
        same(rules.source(4,"List","https://example.org/collection.m3u",200,true),"playlist");
        same(rules.source(3,"Screen","https://example.org/live/channel.m3u8",200,false),"limit");
        for(String url:new String[]{"https://localhost","https://127.0.0.1/","http://example.org/","data:file","https://example.com:88888/","https://[::1]/","file:///tmp/file","https://auth@site.org/","https://sub.local/","https://a.org/a%0dheader","https://a.org/ #bad","https://example.com\\private"})same(OidarRules.valid(url),false);
        same(rules.action(2,0,true),"pause");same(rules.action(3,0,true),"resume");same(rules.action(4,0,true),"prepare");same(rules.action(1,1,true),"none");
        same(rules.action(2,3,true),"stop");same(rules.action(1,1,false),"none");
        same(rules.skip(false,true,true,true),30000);same(rules.skip(false,true,true,false),-15000);same(rules.skip(true,false,true,false),-10000);
        same(rules.value(10,-1,0),-1);same(rules.value(10,12,14),0);same(rules.value(10,120,18),102);
        same(rules.value(11,800,100),5);same(rules.value(11,320,155),2);
        same(OidarRules.clock(4055),"1:07:35");same(OidarRules.clock(12),"0:12");
        System.out.println("PASS   Oidar controls, timing, URL limits, station breaks and nu_ notation   "+checks+" checks");
    }
}
