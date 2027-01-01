// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.Context;
import java.util.*;
import java.io.*;

/** The linked sources are never compiled. Only numeric features are bound to
 * a read-only nu_ program inside Home's signed APK. */
final class Topic {
    private static volatile Topic cached;
    private final Nu nu;
    private final String rank;
    private static final Set<String> STOP=new HashSet<>(Arrays.asList(
        "when","where","how","what","are","will","for","why","does","that","this","the","can","was","who",
        "did","with","and","has","about","into","its","from","which","give","explain","find","tell","some","please"));
    static synchronized Topic get(Context c)throws IOException{
        if(cached==null)cached=new Topic(c);
        return cached;
    }
    private Topic(Context c)throws IOException{
        try(InputStream tokens=c.getAssets().open("tokens.txt");
            InputStream program=c.getAssets().open("policies/Rank.nu")){
            nu=new Nu(tokens);
            byte[] data=new byte[16384];int total=0,n;
            while(total<data.length&&(n=program.read(data,total,data.length-total))!=-1)total+=n;
            if(total==0||total==data.length)throw new IOException("Unexpected policy size");
            rank=new String(data,0,total,"UTF-8");
        }
    }
    static Set<String> terms(String q){
        Set<String> out=new HashSet<>();
        for(String t:q.toLowerCase(Locale.ROOT).split("[^\\p{L}\\p{N}]+")){
            if(t.isEmpty()||STOP.contains(t))continue;
            if(t.length()==1&&t.charAt(0)<128)continue;
            out.add(t);
        }
        return out;
    }
    int score(String q,WebSearch.Hit r,String line,int votes)throws IOException{
        Set<String> want=terms(q),words=terms(r.title+" "+line);
        boolean exact=want.equals(terms(r.title))&&!want.isEmpty();
        int n=0;for(String t:want)if(words.contains(t))n++;
        int pct=want.isEmpty()?100:n*100/want.size();
        boolean detail=(r.source==1||r.source==2)&&line.length()>=36&&!line.equalsIgnoreCase(r.title);
        Map<String,String> args=new HashMap<>();
        args.put("excerpt",Integer.toString(votes));args.put("percent",Integer.toString(pct));
        args.put("exact",exact?"1":"0");args.put("detail",detail?"1":"0");args.put("reference",r.source==1?"1":"0");
        List<Object> out=nu.run(nu.compile(rank,args));
        if(out.size()!=1||!(out.get(0) instanceof Long))throw new IOException("Invalid search score");
        long result=(Long)out.get(0);
        if(result<0||result>24)throw new IOException("Score out of range");
        return (int)result;
    }
}
