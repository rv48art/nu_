// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.os.*;
import android.widget.*;
import java.util.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import org.json.*;

final class NetworkCases {
    final Smoke t;
    final Home h;
    final Auku a;
    final News n;
    final Peers p;
    NetworkCases(Smoke test){
        t=test;h=t.h;a=h.auku;n=a.news;p=a.peers;
    }
    void check(boolean yes,String x){t.require(yes,x);}
    void newsRules()throws Exception{
        for(String sample:new String[]{"What's in the news today?","World news","Read the headlines","what is happening in the world today","news on space","show me the news","auku_ give me today's headlines"})
            check(n.classify(sample)==0,"News grammar "+sample);
        for(String sample:new String[]{"Summarize this news article","translate the news into Spanish","open Music","write about news","open my contacts","What does news mean","read a book","What is happening in the kitchen","Hacker News","Who is my favourite singer","today","tell me a story"})
            check(n.classify(sample)==-1,"Not news "+sample);
        for(int i=1;i<News.LABELS.length;i++)check(n.classify(News.LABELS[i]+" news")==i,"Section "+i);
        check(n.keywords("Latest news about the Moon").equals("moon"),"Device filter");
        check(n.keywords("What’s in the news today?").equals(""),"No extraneous terms");
        for(int topic=0;topic<News.LABELS.length;topic++)for(Object o:n.rules.event(2,topic)){
            String link=News.URLS[topic][((Number)o).intValue()];
            check(!link.isEmpty()&&link.equals(WebSearch.link(link))&&!link.contains("?"),"Fixed HTTPS endpoint");
        }
        check(n.value(1,4321,0,0)<0&&n.value(1,-11,0,0)<0&&n.value(1,1,0,1)<0&&n.value(1,2,1,1)>0,"Publication and filter limits");
        String payload="<rss><channel><item><title><![CDATA[Day & Night]]></title><link>https://www.bbc.com/news/example</link><pubDate>Sun, 20 Dec 2026 10:11:12 GMT</pubDate></item></channel></rss>";
        check(News.parse(0,payload.getBytes(StandardCharsets.UTF_8)).size()==1,"CDATA in a title");
        for(String value:new String[]{payload.replace("https:","http:"),payload.replace("www.bbc.com","bbc.com.untrusted.example"),
                payload.replace("www.bbc.com","untrusted.example@www.bbc.com"),payload.replace("pubDate","other"),"<!DOCTYPE rss>"+payload,"",payload.substring(0,40)}){
            boolean rejected=false;try{News.parse(0,value.getBytes(StandardCharsets.UTF_8));}catch(Exception pass){rejected=true;}
            check(rejected,"Bad news record");
        }
        News.Bundle cache=new News.Bundle();cache.fetched=System.currentTimeMillis()-960000;cache.publishers=1;
        News.Article article=new News.Article(0,"Offline test story","https://www.bbc.com/news/test",cache.fetched);
        cache.items.add(article);cache.items.add(article);
        t.ui(()->{n.saved[0]=cache;n.failed=true;n.show(false);});
        check(t.is(()->t.find(h.root,"Refresh did not complete")!=null&&n.visible.size()==1),"Saved report marked and duplicate rejected");
        t.ui(()->{n.clear();a.open(false);});
        check(t.is(()->n.active==null&&n.saved[0]==null),"No automatic refresh or retained history");
        t.say("PASS  Explicit news grammar, fixed publisher feeds, time limits, safety, local filters and saved-result label.");
    }
    void peers()throws Exception{
        String url="https://gateway.example/v1/chat/completions";
        check(Peers.endpoint(url)&&Peers.endpoint("https://gateway.example/v1beta/openai/chat/completions"),"HTTPS compatible adapter");
        for(String value:new String[]{"http://gateway.example/v1/chat/completions","https://localhost/chat/completions",url+"?key=demo",url+"#no",url+"/",url.replace("gateway","name@gateway"),url.replace("v1",".."),url.replace("v1","%2f"),"javascript:alert(1)","file:///tmp/file"})check(!Peers.endpoint(value),"Endpoint boundary");
        check(p.policy(1,3,true,"test-model",false).equals("review"),"Review required");
        check(p.policy(1,3,true,"test-model",true).equals("chat"),"Explicit session");
        check(p.policy(1,3,false,"test-model",true).equals("endpoint"),"HTTPS validation");
        check(p.policy(1,3,true,"wrong\nmodel",true).equals("model"),"Reject unsafe model");
        check(p.policy(0,2,false,"",true).equals("chooser"),"Share via system");
        check(p.policy(0,0,false,"",true).equals("empty"),"Empty");
        check(p.policy(2,3,false,"",true).equals("read-only")&&p.policy(2,3,false,"",false).equals("block"),"Never execute");
        String question="Give an example of a nu_ stack.",answer="Open Camera.";
        Intent share=p.share(question);
        check(share.getExtras().size()==1&&question.equals(share.getStringExtra(Intent.EXTRA_TEXT))&&share.getData()==null&&share.getClipData()==null,"Only message");
        Peers.Request request=new Peers.Request(url,"test-model",question);
        JSONObject packet=new JSONObject(new String(request.body(),StandardCharsets.UTF_8));
        check(packet.length()==3&&!packet.getBoolean("stream")&&packet.getJSONArray("messages").length()==1,"No conversation or tools");
        JSONObject entry=packet.getJSONArray("messages").getJSONObject(0);
        check(entry.length()==2&&"user".equals(entry.getString("role"))&&entry.getString("content").equals(question),"Only approved prompt");
        byte[] response="{\"choices\":[{\"message\":{\"role\":\"assistant\",\"content\":\"Open Camera.\"}}]}".getBytes(StandardCharsets.UTF_8);
        check(request.parse(response).equals(answer),"Text response");
        for(byte[] b:new byte[][]{{},new byte[Peers.CAP+1],"{\"choices\":[]}".getBytes(StandardCharsets.UTF_8)}){
            boolean refused=false;try{request.parse(b);}catch(Exception pass){refused=true;}check(refused,"Invalid response");
        }
        t.ui(()->{a.open(false);a.submit("ask another AI");});t.checkPage("peers");t.snap("OtherAI");t.tap("Service");t.snap("Service");
        t.ui(()->{
            p.secretField.setText("test-placeholder");p.promptField.setText(question);
            p.source="Local test response";p.showReply(answer);
        });
        check(t.is(()->"peerReply".equals(h.page)&&a.active==null&&t.find(h.root,answer)!=null&&p.secretField==null&&p.inFlight==null),"Remote content is inert");
        t.tap("Clear and disconnect");t.checkPage("auku");
        check(p.text.isEmpty()&&p.address.isEmpty()&&p.reply.isEmpty()&&!p.api,"External session cleared");
        t.say("PASS  Other AI preview, one-message request, temporary credentials, read-only response and disconnect. No third-party request.");
    }
    void live()throws Exception{
        t.ui(()->{a.open(false);a.submit("What's in the news today?");});
        t.until(()->"news".equals(h.page)&&n.active==null,26,"World feed");
        check(n.saved[0]!=null&&n.saved[0].publishers>0&&!n.visible.isEmpty(),"Live news");
        int seen=n.saved[0].publishers;
        t.say("Live world news  "+seen+" publishers, "+n.visible.size()+" distinct recent headlines. Missing "+n.saved[0].unavailable);
        long now=System.currentTimeMillis();
        for(News.Article item:n.visible){
            check(item.allowed(),"Publisher link");
            check(Math.abs(now-item.published)<=(4321*60000L),"Date limit");
        }
        check(t.is(()->a.active==null&&a.web.search==null&&!n.spoken().isEmpty()),"Publisher data instead of generated text");
        t.snap("News");
        t.tap("Choose a section");t.checkPage("newsTopics");t.snap("Sections");t.tap("Technology");
        t.until(()->"news".equals(h.page)&&n.active==null,26,"Technology feed");
        check(n.saved[2]!=null&&n.saved[2].publishers>0&&!n.visible.isEmpty(),"Technology results");
        t.say("Live technology news  "+n.saved[2].publishers+" publishers, "+n.visible.size()+" distinct recent headlines. Missing "+n.saved[2].unavailable);
        t.snap("Technology");
        t.ui(()->{((EditText)t.find(h.root,"Filter headlines here")).setText("nohits987654321");});t.tap("Filter news");
        check(n.visible.isEmpty()&&n.active==null,"Local filter");
        t.tap("Clear filter");check(!n.visible.isEmpty(),"Reset filter");
        t.tap("Refresh");t.ui(()->h.home());
        check(t.is(()->n.active==null),"Cancel on leave");
        t.say("PASS  Live dated headline sources, local filtering, section changes and cancellation.");
    }
    void run()throws Exception{
        t.until(()->a.grammar.isDone(),30,"Ready");
        if(t.suite.equals("headlines"))live();
        else {newsRules();peers();}
    }
}
