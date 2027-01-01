// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.text.Normalizer;
import java.util.*;
import java.util.regex.*;

/** The only input here is a direct command from the user. The signed
 * Route.nu grammar receives word IDs, never prompt text as source code. */
final class Command {
    final String action,argument,phrase;
    Command(String a,String b,String c){action=a;argument=b;phrase=c;}
    private static final Pattern WORD=Pattern.compile("[^\\s\\p{Z}]+");
    private static final Pattern LEAD=Pattern.compile("^(?:(?:hey |ok |okay )?auku(?:_| underscore)?\\b[,! ]*|(?:can|could|would|will) you +|please +){1,3}",Pattern.CASE_INSENSITIVE);
    static String plain(String s){
        return Normalizer.normalize(s,Normalizer.Form.NFKC).toLowerCase(Locale.ROOT)
            .replace('\u2019','\'').replaceAll("[\\p{C}\\s\\p{Z}]+"," ").trim().replaceAll("[.!?,。！？]+$","").trim();
    }
    static String appKey(String s){
        return plain(s).replaceAll("[^\\p{L}\\p{M}\\p{N}]+","");
    }
    static String keyword(String s){
        String k=plain(s).replaceAll("^[\"“‘]+|[：:,;’”\"]+$","");
        return k.matches("wi[‐‑‒–—-]fi")?"wifi":k;
    }
    static final class Grammar {
        final Map<String,Integer> ids=new HashMap<>();
        final Machine rules;
        Grammar(Nu n,String src){
            for(String line:src.split("\\r?\\n")){
                if(!line.startsWith("# @word "))continue;
                String[] parts=line.split(" +");
                int key=Integer.parseInt(parts[2]);
                for(int i=3;i<parts.length;i++)Nu.valid(ids.put(parts[i],key)==null,"Repeated word");
            }
            rules=new Machine(n.compile(src));
        }
        synchronized Command parse(String raw){
            String prompt=LEAD.matcher(raw.trim()).replaceFirst("").trim();
            if(prompt.isEmpty())prompt=raw.trim();
            String phrase=plain(prompt).replaceAll("\\bauku_\\b","auku").replaceFirst(" please$","").trim();
            if(prompt.matches("(?is).*\\s+please[.?!]*$")&&!phrase.startsWith("translate ")&&!phrase.startsWith("summari"))
                prompt=prompt.replaceFirst("(?i)\\s+please[.?!]*$","").trim();
            Object[] inputs={0,0,0,0,0,0,0,0};
            int[] ends=new int[5];
            Matcher words=WORD.matcher(prompt);int n=0;
            while(words.find()){
                int v=ids.getOrDefault(keyword(words.group()),-1);
                if(n<4){inputs[n]=v;ends[n+1]=words.end();}
                if(v>=11&&v<=13)inputs[v-6]=1;
                n++;
            }
            inputs[4]=n;
            List<Object> out=rules.event(inputs);
            Nu.valid(out.size()==2&&out.get(0) instanceof String&&out.get(1) instanceof Long,"Command result");
            int consumed=((Long)out.get(1)).intValue();
            Nu.valid(consumed>=0&&consumed<=4&&consumed<=n,"Invalid prefix");
            String argument=prompt.substring(ends[consumed]).trim();
            String action=(String)out.get(0);
            if(action.equals("open"))argument=argument.replaceFirst("(?i)[.?!]+$","").trim();
            return new Command(action,argument,phrase);
        }
    }
}
