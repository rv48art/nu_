// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.Context;
import android.net.Uri;
import android.os.*;
import android.text.Html;
import art.nu.policy.Rules;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import java.net.*;
import javax.net.ssl.HttpsURLConnection;
import java.nio.charset.StandardCharsets;
import org.json.*;

/** Fetch structured results only after an explicit Web request. No ambient
 * conversation, clipboard, location, hardware ID, cookies or app inventory.
 * Search result links are display data. This client never follows them. */
final class WebSearch {
    static final String[] SOURCES={"All sources","Wikipedia","Wiby","Hacker News","Crossref"};
    static final String[] LABELS={"All sources","Reference","Open web","Technology","Research"};
    private static final ExecutorService POOL=Executors.newFixedThreadPool(4,r->{
        Thread t=new Thread(r,"auku_-source");t.setDaemon(true);return t;
    });
    private static final ExecutorService WORK=Executors.newSingleThreadExecutor();
    private final Set<HttpsURLConnection> calls=Collections.synchronizedSet(new HashSet<>());
    private final Set<Future<?>> work=Collections.synchronizedSet(new HashSet<>());
    private volatile boolean cancelled;
    private static final int LIMIT=196608;
    static String label(int scope){
        return scope==0?"Wikipedia, Wiby, Hacker News (Algolia) and Crossref":scope==3?"Hacker News (Algolia)":SOURCES[scope];
    }
    static boolean sensitive(String q){
        // A reminder, not a classifier. People must still review every query.
        if(q.indexOf('\n')>=0||q.indexOf('\r')>=0||q.indexOf('\t')>=0||q.contains("://")||q.startsWith("/"))return true;
        String t=q.toLowerCase(Locale.ROOT);
        if(t.matches(".*(?:[^\\s@]+@[^\\s@]+\\.[^\\s@]+|(?:\\d[ -]?){12,}|[a-z0-9_-]{38,}|[a-z]:\\\\|[?&](?:key|token|password|auth)=).*"))return true;
        if(t.matches(".*\\b(?:password|passphrase|api[ _-]?key|secret|pin|token|login|credentials|bearer)\\s*(?:[:=]|is\\s+|\\d).*"))return true;
        for(int i=0;i<q.length();i++){
            int c=q.codePointAt(i);
            if(Character.isISOControl(c)||Character.getType(c)==Character.FORMAT||Character.getType(c)==Character.SURROGATE)return true;
            if(Character.isSupplementaryCodePoint(c))i++;
        }
        return false;
    }
    static int policy(Context c,String query,boolean submitted,boolean enabled)throws IOException{
        int len=query.codePointCount(0,query.length());
        return Rules.evaluate(c,"WebScope","requested",submitted,"enabled",enabled,"private",len>300||sensitive(query),"length",len);
    }
    static String endpoint(int src,String query)throws IOException{
        String q=Uri.encode(query);
        switch(src){
            case 1:return "https://en.wikipedia.org/w/rest.php/v1/search/page?limit=5&q="+q;
            case 2:return "https://wiby.me/json/?q="+q;
            case 3:return "https://hn.algolia.com/api/v1/search?tags=story&hitsPerPage=6&query="+q;
            case 4:return "https://api.crossref.org/works?rows=5&select=title,DOI,publisher,issued&query.bibliographic="+q;
            default:throw new IOException("Unknown search provider");
        }
    }
    static String plain(String raw,int maximum){
        if(raw==null||raw.length()>8192||raw.equals("null"))return "";
        String s=raw.replaceAll("<[^>]{0,512}>"," ");
        if(s.contains("&"))s=Html.fromHtml(s.replace("<","&lt;"),Html.FROM_HTML_MODE_COMPACT).toString();
        s=s.replaceAll("[\\p{Cf}\\p{Cc}\\p{Z}\\s]+"," ").replaceAll(" +([.,!?\\):;])","$1").trim();
        if(s.codePointCount(0,s.length())>maximum)s=s.substring(0,s.offsetByCodePoints(0,maximum-1)).trim()+"…";
        return s;
    }
    static String link(String raw){
        if(raw==null||!raw.startsWith("https://")||raw.length()>1536||raw.indexOf('\\')>=0)return "";
        String folded=raw.toLowerCase(Locale.ROOT);
        if(folded.contains("%0a")||folded.contains("%0d")||folded.contains("%00"))return "";
        try{
            URI u=new URI(raw);
            String host=u.getHost();
            if(u.getRawUserInfo()!=null||host==null||!host.equals(u.getRawAuthority())||u.getPort()!=-1||
               host.length()>253||!host.matches("(?i)[a-z0-9-]+(?:\\.[a-z0-9-]+)*\\.[a-z]{2,36}"))return "";
            String h=host.toLowerCase(Locale.ROOT);
            if(h.contains("xn--")||h.endsWith(".local")||h.endsWith(".internal")||h.endsWith(".lan")||
               h.endsWith(".localhost")||h.endsWith(".test")||h.endsWith(".home")||h.endsWith(".onion"))return "";
            Uri uri=Uri.parse(u.toASCIIString());
            return "https".equals(uri.getScheme())&&host.equals(uri.getHost())?uri.toString():"";
        }catch(Exception invalid){return "";}
    }
    static final class Hit {
        final String title,summary,url,host;
        final int source;
        Hit(int src,String t,String s,String raw){
            title=plain(t,125);summary=plain(s,310);source=src;url=link(raw);
            host=url.isEmpty()?"":Uri.parse(url).getHost();
        }
    }
    static final class Report {
        final List<Hit> hits=new ArrayList<>();
        final List<String> offline=new ArrayList<>();
        int count,scope;
        String quick="",failure="";
        long at;
        String sample(Hit r){
            if(r.source==1||r.source==2){
                String plain=r.summary;
                if(plain.length()>=36){
                    java.util.regex.Matcher m=java.util.regex.Pattern.compile("[.!?](?:\\s|$)").matcher(plain);
                    while(m.find())if(m.start()>=30&&m.start()<=255){
                        String line=plain.substring(0,m.start()+1);
                        if(r.source==2&&line.startsWith(r.title))return r.title;
                        return line;
                    }
                    String shortLine=WebSearch.plain(plain,200);
                    return shortLine;
                }
            }
            return r.title;
        }
        String evidence(){
            StringBuilder facts=new StringBuilder();int n=0;
            for(Hit r:hits)facts.append("[").append(++n).append("] ").append(plain(sample(r),172)).append('\n');
            return facts.toString();
        }
        static boolean repeated(String left,String right){
            Set<String> a=terms(left),b=terms(right);
            int n=Math.min(a.size(),b.size());
            if(n<4)return left.equalsIgnoreCase(right);
            a.retainAll(b);return a.size()*100>=n*72;
        }
        static Set<String> terms(String text){
            Set<String> out=new HashSet<>();
            for(String s:text.toLowerCase(Locale.ROOT).split("[^\\p{L}\\p{N}]+"))if(s.length()>2)out.add(s);
            return out;
        }
        // The decoder chooses numbers only. A source excerpt always comes
        // verbatim from the matching display record after normalization.
        String highlights(Context c,String query,String vote)throws IOException{
            String safe=vote.trim();
            if(!safe.matches("(?:\\[[1-6]\\]|[1-6])(?:[, \\n]+(?:\\[[1-6]\\]|[1-6]))?"))safe="";
            String[] words=query.toLowerCase(Locale.ROOT).split("[^\\p{L}\\p{N}]+");
            Map<Integer,Integer> scores=new LinkedHashMap<>();
            for(int i=0;i<hits.size();i++){
                Hit r=hits.get(i);
                String excerpt=sample(r);
                String line=(r.title+" "+excerpt).toLowerCase(Locale.ROOT);
                int overlap=0;
                for(String part:words)if(part.length()>1&&line.contains(part))overlap++;
                boolean sentence=excerpt.length()>32&&(r.source==1||r.source==2)&&excerpt.matches(".*[.!?]$");
                int score=Rules.evaluate(c,"Excerpt","eligible",!r.url.isEmpty()&&!excerpt.isEmpty(),
                    "overlap",overlap,"sentence",sentence,"chosen",safe.contains(Integer.toString(i+1)));
                if(score>0)score=Topic.get(c).score(query,r,excerpt,score);
                if(score>0)scores.put(i,score);
            }
            List<Integer> order=new ArrayList<>(scores.keySet());
            order.sort((a,b)->Integer.compare(scores.get(b),scores.get(a)));
            StringBuilder output=new StringBuilder();Set<String> seen=new HashSet<>();
            for(int i:order){
                Hit r=hits.get(i);String s=sample(r);
                if(!seen.isEmpty()&&(!s.matches(".*[.!?]$")||scores.get(i)<Math.max(8,scores.get(order.get(0))-6)||repeated(seen.iterator().next(),s)))continue;
                if(!seen.add(s))continue;
                if(output.length()>0)output.append("\n\n");
                output.append("[").append(i+1).append("] ").append(s);
                if(seen.size()==2)break;
            }
            return output.toString();
        }
    }
    static List<Hit> parse(int id,String raw)throws Exception{
        List<Hit> out=new ArrayList<>();
        JSONArray data;
        switch(id){
            case 1:data=new JSONObject(raw).getJSONArray("pages");break;
            case 2:data=new JSONArray(raw);break;
            case 3:data=new JSONObject(raw).getJSONArray("hits");break;
            case 4:data=new JSONObject(raw).getJSONObject("message").getJSONArray("items");break;
            default:throw new IOException();
        }
        for(int i=0;i<Math.min(25,data.length())&&out.size()<5;i++){
            JSONObject o=data.optJSONObject(i);if(o==null)continue;
            String title=o.optString("title",""),body="",url="";
            if(id==1){
                long n=o.optLong("id",-1);if(n<=0)continue;
                url="https://en.wikipedia.org/?curid="+n;body=o.optString("excerpt","");
                if(body.isEmpty())body=o.optString("description","");
            }else if(id==2){
                title=o.optString("Title","");body=o.optString("Snippet","");url=o.optString("URL","");
            }else if(id==3){
                String key=o.optString("objectID","");
                if(!key.matches("[0-9]{1,14}"))continue;
                url="https://news.ycombinator.com/item?id="+key;
                String from=link(o.optString("url",""));
                body=(from.isEmpty()?"Discussion":Uri.parse(from).getHost())+"  ·  "+Math.max(0,o.optInt("num_comments"))+" comments";
            }else{
                JSONArray titles=o.optJSONArray("title");if(titles==null)continue;
                title=titles.optString(0,"");
                String doi=o.optString("DOI","");
                if(!doi.matches("10\\.[0-9]{4,10}/[-_./:;()a-zA-Z0-9]+"))continue;
                url="https://doi.org/"+doi;
                body=o.optString("publisher","");JSONObject date=o.optJSONObject("issued");
                JSONArray parts=date==null?null:date.optJSONArray("date-parts");
                if(parts!=null&&parts.optJSONArray(0)!=null){
                    int year=parts.optJSONArray(0).optInt(0);
                    if(year>1000&&year<3000)body+=(body.isEmpty()?"":" · ")+year;
                }
            }
            Hit result=new Hit(id,title,body,url);
            if(!result.title.isEmpty()&&!result.url.isEmpty())out.add(result);
        }
        return out;
    }
    private void check()throws InterruptedException{if(cancelled||Thread.currentThread().isInterrupted())throw new InterruptedException();}
    static String intro(String json,String id)throws Exception{
        JSONArray list=new JSONObject(json).getJSONObject("query").getJSONArray("pages");
        if(list.length()!=1)return "";
        JSONObject page=list.getJSONObject(0);
        if(!id.equals(Long.toString(page.optLong("pageid",-1))))return "";
        String extract=page.optString("extract","");
        if(extract.length()<36||extract.length()>4096)return "";
        return plain(extract,310);
    }
    static List<Hit> reference(String raw)throws Exception{
        JSONObject root=new JSONObject(raw);List<Hit> hits=new ArrayList<>();
        if(root.has("error"))throw new IOException("Provider rejected request");
        if(root.optJSONObject("query")==null&&root.has("batchcomplete"))return hits;
        JSONArray pages=root.getJSONObject("query").getJSONArray("pages");
        TreeMap<Integer,Hit> ranked=new TreeMap<>();
        for(int i=0;i<Math.min(pages.length(),8);i++){
            JSONObject row=pages.getJSONObject(i);
            long id=row.optLong("pageid",-1);
            int rank=row.optInt("index",-1);
            if(id<1||id>999999999999L||rank<1||rank>5||row.optInt("ns",0)!=0)continue;
            Hit hit=new Hit(1,row.optString("title",""),row.optString("extract",""),"https://en.wikipedia.org/?curid="+id);
            if(!hit.title.isEmpty()&&!hit.url.isEmpty())ranked.put(rank,hit);
        }
        hits.addAll(ranked.values());return hits;
    }
    static final class Status extends IOException{
        final int code;
        Status(int code){super("Request status "+code);this.code=code;}
    }
    // One query binds titles, page ids, ranks and introductions. Only retry
    // transient connection failures and only at the selected provider.
    private List<Hit> read(int src,String query,boolean fast)throws Exception{
        check();
        if(src==1&&fast){
            try{
                String address="https://en.wikipedia.org/w/api.php?action=query&generator=search&gsrlimit=5&prop=extracts&exintro=1&explaintext=1&exchars=500&exlimit=5&format=json&formatversion=2&gsrsearch="+Uri.encode(query);
                return reference(request(address));
            }catch(SocketTimeoutException|SocketException|UnknownHostException transientError){
                check();Thread.sleep(320);check();
            }
        }
        return parse(src,request(endpoint(src,query)));
    }
    private String request(String address)throws Exception{
        check();
        HttpsURLConnection cn=(HttpsURLConnection)new URL(address).openConnection();
        calls.add(cn);
        try{
            check();
            cn.setInstanceFollowRedirects(false);cn.setUseCaches(false);
            boolean shortRead=address.contains("&generator=search&");
            cn.setConnectTimeout(shortRead?3100:5500);cn.setReadTimeout(shortRead?4100:6200);
            cn.setRequestProperty("User-Agent","auku_/0.4 (nu_ Home; Android; art.nu.home; interactive search)");
            cn.setRequestProperty("Accept","application/json");
            cn.setRequestProperty("Accept-Encoding","identity");
            cn.setRequestProperty("Cache-Control","no-store");
            int status=cn.getResponseCode();if(status!=200)throw new Status(status);
            if(cn.getContentLengthLong()>LIMIT||!cn.getURL().toString().equals(address))throw new IOException();
            try(InputStream in=new BufferedInputStream(cn.getInputStream());ByteArrayOutputStream buf=new ByteArrayOutputStream()){
                byte[] chunk=new byte[4096];int n;
                while((n=in.read(chunk))!=-1){check();if(buf.size()+n>LIMIT)throw new IOException();buf.write(chunk,0,n);}
                check();
                return buf.toString("UTF-8");
            }catch(StackOverflowError deeplyNested){throw new IOException("Malformed provider response");}
        }finally{calls.remove(cn);cn.disconnect();}
    }
    void cancel(){
        cancelled=true;
        synchronized(work){for(Future<?> f:work)f.cancel(true);}
        HttpsURLConnection[] pending;
        synchronized(calls){pending=calls.toArray(new HttpsURLConnection[0]);}
        if(pending.length!=0)POOL.execute(()->{for(HttpsURLConnection c:pending)c.disconnect();});
    }
    Report lookup(Context context,int scope,String query,boolean submitted,boolean enabled)throws Exception{
        return lookup(context,scope,query,submitted,enabled,false);
    }
    Report lookup(Context context,int scope,String query,boolean submitted,boolean enabled,boolean fast)throws Exception{
        check();
        if(scope<0||scope>=SOURCES.length||policy(context,query,submitted,enabled)!=1)throw new IOException("Web search is off or this query needs review");
        long deadline=SystemClock.elapsedRealtime()+(fast?9700L:12500L);
        Map<Integer,Future<List<Hit>>> tasks=new LinkedHashMap<>();
        for(int i=1;i<SOURCES.length;i++)if(scope==0||i==scope){
            check();final int id=i;
            Future<List<Hit>> f=POOL.submit(()->read(id,query,fast));tasks.put(id,f);work.add(f);
        }
        Report reply=new Report();reply.scope=scope;
        List<List<Hit>> rows=new ArrayList<>();
        for(Map.Entry<Integer,Future<List<Hit>>> part:tasks.entrySet()){
            check();
            Future<List<Hit>> task=part.getValue();
            try{
                rows.add(task.get(Math.max(0,deadline-SystemClock.elapsedRealtime()),TimeUnit.MILLISECONDS));reply.count++;
            }catch(ExecutionException|TimeoutException|CancellationException err){
                Throwable cause=err.getCause();
                if(cause instanceof Status)reply.failure="HTTP "+((Status)cause).code;
                else if(err instanceof TimeoutException||cause instanceof SocketTimeoutException)reply.failure="Timed out";
                else if(cause instanceof UnknownHostException)reply.failure="Network unavailable";
                else reply.failure="No provider response";
                task.cancel(true);reply.offline.add(SOURCES[part.getKey()]);
            }finally{work.remove(task);}
        }
        check();
        Set<String> seen=new HashSet<>();
        outer:for(int pos=0;pos<5;pos++)for(List<Hit> row:rows)if(row.size()>pos&&seen.add(row.get(pos).url)){
            reply.hits.add(row.get(pos));if(reply.hits.size()==6)break outer;
        }
        if(fast&&!reply.hits.isEmpty())try{reply.quick=reply.highlights(context,query,"");}catch(Exception ignored){}
        reply.at=System.currentTimeMillis();
        return reply;
    }
    interface Answer{void show(Report report);}
    void start(Context c,String query,int scope,Answer update){start(c,query,scope,false,update);}
    void start(Context c,String query,int scope,boolean fast,Answer update){
        Context app=c.getApplicationContext();
        Handler main=new Handler(Looper.getMainLooper());
        WORK.execute(()->{
            try{
                Report results=lookup(app,scope,query,true,true,fast);
                if(!cancelled)main.post(()->{if(!cancelled)update.show(results);});
            }catch(Exception|LinkageError problem){
                if(!cancelled)main.post(()->{if(!cancelled)update.show(null);});
            }
        });
    }
}
