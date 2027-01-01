// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;

import android.text.TextUtils;
import android.util.Xml;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.util.*;
import java.util.concurrent.*;
import java.nio.charset.StandardCharsets;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.io.*;
import java.net.*;
import javax.net.ssl.HttpsURLConnection;
import org.xmlpull.v1.XmlPullParser;

/** An explicit reader for dated publisher RSS. No query terms, accounts,
 * chat history or document text are included in network requests. */
final class News {
    static final String[] LABELS={"World","Sport","Technology","Business","Science","Health","Culture","UK","US","Africa"};
    static final String[] NAMES={"BBC News","The Guardian","NPR","UN News"};
    static final String[][] URLS={
        {"https://feeds.bbci.co.uk/news/world/rss.xml","https://www.theguardian.com/world/rss","https://feeds.npr.org/1001/rss.xml","https://news.un.org/feed/subscribe/en/news/all/rss.xml"},
        {"https://feeds.bbci.co.uk/sport/rss.xml","https://www.theguardian.com/uk/sport/rss"},
        {"https://feeds.bbci.co.uk/news/technology/rss.xml","https://www.theguardian.com/uk/technology/rss"},
        {"https://feeds.bbci.co.uk/news/business/rss.xml","https://www.theguardian.com/uk/business/rss"},
        {"https://feeds.bbci.co.uk/news/science_and_environment/rss.xml","https://www.theguardian.com/science/rss"},
        {"https://feeds.bbci.co.uk/news/health/rss.xml","https://www.theguardian.com/society/health/rss"},
        {"https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml","https://www.theguardian.com/uk/culture/rss"},
        {"https://feeds.bbci.co.uk/news/uk/rss.xml","https://www.theguardian.com/uk-news/rss"},
        {"https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml","","https://feeds.npr.org/1003/rss.xml"},
        {"https://feeds.bbci.co.uk/news/world/africa/rss.xml","","","https://news.un.org/feed/subscribe/en/news/region/africa/feed/rss.xml"}
    };
    static final String[][] HOSTS={
        {"www.bbc.com","www.bbc.co.uk","bbc.com","bbc.co.uk"},
        {"www.theguardian.com","theguardian.com"},
        {"www.npr.org","npr.org"},{"news.un.org"}
    };
    static final int CAP=896*1024;
    static final ExecutorService POOL=Executors.newFixedThreadPool(4);
    static final class Article {
        final WebSearch.Hit hit;
        final int source;
        final long published;
        int score;
        Article(int provider,String title,String link,long when){
            hit=new WebSearch.Hit(1,title,"",link);
            source=provider;published=when;
        }
        boolean allowed(){
            return !hit.title.isEmpty()&&!hit.host.isEmpty()&&published>0&&Arrays.asList(HOSTS[source]).contains(hit.host);
        }
    }
    static final class Bundle {
        final List<Article> items=new ArrayList<>();
        final List<String> unavailable=new ArrayList<>();
        long fetched;
        int publishers;
    }
    static final class Batch {
        final List<Future<?>> work=new ArrayList<>();
        volatile boolean cancelled;
        void cancel(){cancelled=true;for(Future<?> f:work)f.cancel(true);}
    }
    final Auku owner;
    final Home h;
    final Machine rules;
    final Map<String,Integer> terms=new HashMap<>();
    final Bundle[] saved=new Bundle[LABELS.length];
    final List<Article> visible=new ArrayList<>();
    Batch active;
    int section,limit=9;
    boolean failed;
    String filter="";
    News(Auku a){
        owner=a;h=a.h;rules=a.packageProgram("News");
        try {
            for(String line:a.program("News").split("\n")){
                if(!line.startsWith("# @terms "))continue;
                String[] words=line.split(" ");
                for(int i=3;i<words.length;i++)terms.put(words[i],Integer.parseInt(words[2]));
            }
        }catch(IOException ex){throw new IllegalStateException("Missing news grammar");}
    }
    int classify(String s){
        String query=Command.plain(s).replaceFirst("^(?:hey )?auku_?[, ]+","");
        if(query.isEmpty()||query.length()>220)return -1;
        String[] parts=query.replaceAll("[^\\p{L}\\p{N}]+"," ").trim().split(" +");
        int first=0,noun=0,request=0,now=0,activity=0,question=0,topic=0,words=0;
        for(int i=0;i<parts.length;i++){
            String w=parts[i];int t=terms.getOrDefault(w,0);
            if(w.equals("us")&&(i==0||i>0&&parts[i-1].equals("the")||i+1<parts.length&&parts[i+1].equals("news")&&i>1))t=14;
            if(first==0&&t!=6)first=t==0?-1:t;
            switch(t){
            case 1:noun=1;break;
            case 2:if(i==0||i<5&&first==2)request=1;break;
            case 3:now=1;break;
            case 4:if(i<=2)question=1;break;
            case 5:activity=1;break;
            case 6:break;
            case 0:words++;break;
            default:if(topic==0)topic=t-6;
            }
        }
        boolean other=query.matches("(?i)^(?:search (?:the )?web|look up|explain|write|translate|summari[sz]e|what does|what is a|define|code|open my|stop|play a|open (?:the )?news app|how to)\\b.*")
                ||query.matches("(?i).*\\b(?:hacker news|news app|news podcast|news station|news reader|news channel|fake news|news article|news story|news from my|bad news|good news|news feed url)\\b.*")
                ||(first<0&&noun!=0&&words>3);
        return value(0,first,noun,request,now,activity,question,topic,other?1:0,parts.length,words);
    }
    String keywords(String q){
        List<String> keep=new ArrayList<>();
        for(String word:Command.plain(q).replaceAll("[^\\p{L}\\p{N}]+"," ").split(" +")){
            if(keep.size()>=5)break;
            if(word.length()>=2&&!terms.containsKey(word)&&!word.equals("auku")&&!word.equals("hey"))keep.add(word);
        }
        return TextUtils.join(" ",keep);
    }
    int value(Object... input){return ((Number)rules.event(input).get(0)).intValue();}
    static long date(String time){
        try{return ZonedDateTime.parse(time.trim(),DateTimeFormatter.RFC_1123_DATE_TIME).toInstant().toEpochMilli();}
        catch(Exception ex){return -1;}
    }
    static List<Article> parse(int provider,byte[] bytes)throws Exception{
        if(provider<0||provider>=NAMES.length||bytes.length==0||bytes.length>CAP)throw new IOException();
        String body=new String(bytes,StandardCharsets.UTF_8);
        if(body.indexOf('\0')>=0||body.contains("<!DOCTYPE")||body.contains("<!ENTITY"))throw new IOException();
        XmlPullParser xml=Xml.newPullParser();
        xml.setFeature(XmlPullParser.FEATURE_PROCESS_DOCDECL,false);
        xml.setInput(new StringReader(body));
        List<Article> items=new ArrayList<>();
        String title="",link="",when="";
        int item=-1,tokens=0;
        for(int event=xml.getEventType();event!=XmlPullParser.END_DOCUMENT;event=xml.next()){
            if(Thread.currentThread().isInterrupted()||++tokens>60000||xml.getDepth()>28)throw new IOException();
            if(event==XmlPullParser.START_TAG){
                String field=xml.getName();
                if(field.equals("item")&&item<0){
                    title=link=when="";item=xml.getDepth();
                }else if(item>0&&xml.getDepth()==item+1){
                    if(field.equals("title"))title=xml.nextText();
                    else if(field.equals("link"))link=xml.nextText().trim();
                    else if(field.equals("pubDate"))when=xml.nextText();
                }
            }else if(event==XmlPullParser.END_TAG&&item>0&&xml.getDepth()==item&&xml.getName().equals("item")){
                item=-1;
                if(link.length()>1536||title.length()>2800||when.length()>90)continue;
                Article a=new Article(provider,title,link,date(when));
                if(a.allowed())items.add(a);
                if(items.size()>=90)break;
            }
        }
        if(items.isEmpty())throw new IOException();
        return items;
    }
    static List<Article> get(int topic,int source)throws Exception{
        URL target=new URL(URLS[topic][source]);
        HttpsURLConnection cn=(HttpsURLConnection)target.openConnection();
        cn.setInstanceFollowRedirects(false);cn.setUseCaches(false);
        cn.setConnectTimeout(6000);cn.setReadTimeout(6000);
        cn.setRequestProperty("User-Agent","nu_ Home/0.4.3 (personal feed reader)");
        cn.setRequestProperty("Accept","application/rss+xml, application/xml, text/xml");
        cn.setRequestProperty("Accept-Encoding","identity");
        try{
            if(cn.getResponseCode()!=200||cn.getContentLengthLong()>CAP)throw new IOException();
            byte[] buf=new byte[16384];int n;
            try(InputStream input=cn.getInputStream();ByteArrayOutputStream data=new ByteArrayOutputStream()){
                while((n=input.read(buf))!=-1){
                    if(Thread.currentThread().isInterrupted()||data.size()+n>CAP)throw new IOException();
                    data.write(buf,0,n);
                }
                return parse(source,data.toByteArray());
            }
        }finally{cn.disconnect();}
    }
    void stop(){
        if(active!=null){active.cancel();active=null;}
    }
    void clear(){
        stop();Arrays.fill(saved,null);visible.clear();section=0;limit=9;filter="";failed=false;
    }
    void ask(String q,int category,boolean voice){
        section=category;filter=keywords(q);limit=9;
        owner.profile.step("News.nu","Selected "+LABELS[section]+". Topic filtering stays on this device.");
        fetch(voice);
    }
    void open(){
        section=0;filter="";limit=9;failed=false;
        if(saved[0]==null||System.currentTimeMillis()-saved[0].fetched>300000)fetch(false);
        else show(false);
    }
    void fetch(boolean voice){
        int topic=section;failed=false;limit=9;
        show(true);
        final int generation=h.generation;
        final Batch batch=new Batch();active=batch;
        final Map<Integer,Future<List<Article>>> futures=new LinkedHashMap<>();
        for(Object field:rules.event(2,topic)){
            int id=((Number)field).intValue();
            Future<List<Article>> f=POOL.submit(()->get(topic,id));
            batch.work.add(f);futures.put(id,f);
        }
        batch.work.add(owner.quick.submit(()->{
            long deadline=android.os.SystemClock.elapsedRealtime()+12900;
            Bundle result=new Bundle();
            for(Map.Entry<Integer,Future<List<Article>>> entry:futures.entrySet()){
                if(batch.cancelled)return;
                try{
                    List<Article> list=entry.getValue().get(Math.max(0,deadline-android.os.SystemClock.elapsedRealtime()),TimeUnit.MILLISECONDS);
                    result.items.addAll(list);result.publishers++;
                }catch(Exception e){entry.getValue().cancel(true);result.unavailable.add(NAMES[entry.getKey()]);}
            }
            result.fetched=System.currentTimeMillis();
            h.main.post(()->{
                if(batch.cancelled||active!=batch||h.isDestroyed()||h.paused||h.generation!=generation||!"news".equals(h.page))return;
                active=null;failed=result.publishers==0;
                if(!failed)saved[topic]=result;
                show(false);
                owner.profile.step("News.nu",failed?"Could not refresh the published feeds.":result.publishers+" feeds responded. "+visible.size()+" recent matching headlines.");
                if(voice&&!failed&&!visible.isEmpty())owner.voice.respond(spoken());
            });
        }));
    }
    String spoken(){
        StringBuilder text=new StringBuilder("Recent headlines. ");
        for(Article article:visible.subList(0,Math.min(3,visible.size())))
            text.append(NAMES[article.source]).append(". ").append(article.hit.title).append(". ");
        return text.toString();
    }
    void rank(Bundle b,long clock){
        visible.clear();Set<String> seen=new HashSet<>();
        String[] terms=filter.isEmpty()?new String[0]:Command.plain(filter).split("\\s+");
        List<Article> sorted=new ArrayList<>();
        for(Article item:b.items){
            String key=Command.plain(item.hit.title);int matches=0;
            for(String term:terms)if(key.contains(term))matches++;
            long minutes=(clock-item.published)/60000;
            if(minutes>4320||minutes< -10)continue;
            int score=value(1,minutes,matches,terms.length);
            if(score<0||!seen.add(key)||!seen.add(item.hit.url))continue;
            item.score=score;sorted.add(item);
        }
        sorted.sort((a,c)->a.score!=c.score?Integer.compare(c.score,a.score):Long.compare(c.published,a.published));
        Set<Integer> providers=new HashSet<>();
        for(Article a:sorted)if(value(3,terms.length,providers.contains(a.source)?1:0)!=0){
            providers.add(a.source);visible.add(a);
        }
        for(Article a:sorted)if(!visible.contains(a))visible.add(a);
    }
    String dateLabel(long epoch){
        return Instant.ofEpochMilli(epoch).atZone(ZoneId.systemDefault())
            .format(DateTimeFormatter.ofPattern("d MMM  ·  HH:mm",Locale.getDefault()));
    }
    void show(boolean pending){
        h.screen("news",()->{if(owner.routines.run.readingNews())owner.routines.run.leaveNews();else owner.open(false);});
        h.heading("auku_","Search","News topics",this::topics);
        owner.web.tabs(2);
        LinearLayout row=h.row();row.setGravity(Gravity.CENTER_VERTICAL);
        TextView title=h.label(LABELS[section],29,h.fg,true);
        title.setLetterSpacing(-.024f);h.grow(row,title);h.space(row,8);
        TextView refresh=h.pill(pending?"Cancel":"Refresh",false,()->{
            if(pending){stop();failed=true;show(false);}else fetch(false);
        });
        refresh.setTextSize(14);h.pad(refresh,15,8);row.addView(refresh,h.lp(Ui.AUTO,47));
        h.add(row);h.gap(8);
        h.add(h.tile("Globe","Choose a section","World, sport, technology and more","Next",this::topics));
        h.gap(12);visible.clear();
        Bundle result=saved[section];
        if(pending){
            ProgressBar p=new ProgressBar(h,null,android.R.attr.progressBarStyleHorizontal);
            p.setIndeterminate(true);
            h.add(p);h.gap(7);h.hint("Getting dated headlines from publishers…");
            h.gap(14);h.hint("Your topic stays here. Publishers receive the section request and your IP address.");
            return;
        }
        if(failed){
            h.add(h.label(result==null?"No news connection":"Refresh did not complete",17,h.fg,true));
            h.gap(7);h.hint(result==null?"Check your connection and tap Refresh.":"Showing the previous headlines from this session. Tap Refresh to try again.");h.gap(15);
        }
        if(result==null)return;
        long now=System.currentTimeMillis();
        rank(result,now);
        String stamp=failed||now-result.fetched>300000?"Saved":"Checked";
        h.hint(stamp+"  "+dateLabel(result.fetched)+"  ·  "+result.publishers+(result.publishers==1?" feed":" feeds"));
        if(!result.unavailable.isEmpty()){h.gap(6);h.hint("Unavailable  ·  "+TextUtils.join(", ",result.unavailable));}
        h.gap(12);
        LinearLayout line=h.row();
        EditText search=h.field(filter,"Filter headlines here",false,90);
        search.setSingleLine(true);search.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        search.setTextSize(15);
        Runnable run=()->{filter=search.getText().toString().trim();limit=9;show(false);};
        search.setOnEditorActionListener((v,action,e)->{if(action==EditorInfo.IME_ACTION_SEARCH){run.run();return true;}return false;});
        h.grow(line,search);h.space(line,7);
        line.addView(h.icon("Search","Filter news",run),h.lp(48,52));h.add(line);h.gap(7);
        if(!filter.isEmpty()){h.add(h.pill("Clear filter",false,()->{filter="";limit=9;show(false);}));h.gap(8);}
        int n=Math.min(limit,visible.size());
        if(n==0){h.gap(12);h.hint(filter.isEmpty()?"No dated reports from the last 72 hours. Try another section.":"No recent titles match. Try a shorter topic, clear the filter or use Web search.");}
        else {
            for(int i=0;i<n;i++){
                Article entry=visible.get(i);LinearLayout card=h.col();h.pad(card,3,14);
                h.add(card,h.label(NAMES[entry.source]+"  ·  "+dateLabel(entry.published),13,h.accent,true));
                h.space(card,6);
                TextView text=h.label(entry.hit.title,i==0?21:17,h.fg,true);text.setLineSpacing(h.dp(2),1.01f);
                h.add(card,text);h.button(card,"Read "+entry.hit.title,0,13,0,()->owner.web.visit(entry.hit));h.add(card);h.rule(h.body);
            }
            if(n<visible.size()){
                h.gap(15);
                h.add(h.pill("More headlines",false,()->{
                    int y=h.scroll.getScrollY();limit+=9;show(false);
                    View sc=h.scroll;sc.post(()->sc.scrollTo(0,y));
                }));
            }
        }
        h.gap(18);h.hint("Headlines from publisher feeds, dated within 72 hours. Times are local. Open a story to check the reporting. No topic text is sent.");
        h.gap(10);h.add(h.pill("How auku_ selected these",false,owner.profile::process));h.gap(24);
    }
    void topics(){
        h.screen("newsTopics",()->show(false));h.heading("News sections");
        h.hint("Tap a section to refresh it online. Publishers see your connection address. Filters stay on this device.");h.gap(14);
        for(int i=0;i<LABELS.length;i++){
            int next=i;List<String> publishers=new ArrayList<>();
            for(Object id:rules.event(2,i))publishers.add(NAMES[((Number)id).intValue()]);
            h.option(i==section?"Check":"Globe",LABELS[i],TextUtils.join("  ·  ",publishers),()->{
                filter="";section=next;fetch(false);
            });
        }
    }
}
