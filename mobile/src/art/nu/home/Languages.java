// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.util.*;
import java.util.regex.*;
import java.text.Normalizer;

final class Languages {
    static final Pattern TARGET=Pattern.compile("[\\p{L}\\p{M}][\\p{L}\\p{M} '\\u2019().-]{0,62}");
    static final Pattern TRAILING=Pattern.compile("(?isu)^(.+)\\s+(?:into|to|in)\\s+([^\\n]{2,62})[?.!]*$");
    static final Pattern LEADING=Pattern.compile("(?isu)^(?:to|into|in)\\s+([\\p{L}\\p{M} ().'-]{2,61}?)\\s*[:：,]\\s*(.+)$");
    static String key(String s){
        return Normalizer.normalize(s,Normalizer.Form.NFD).toLowerCase(Locale.ROOT)
            .replaceAll("\\p{M}+","").replaceAll("[^\\p{L}\\p{N}]+"," ").trim();
    }
    static String name(String code){return Locale.forLanguageTag(code).getDisplayName(Locale.ENGLISH);}
    static final class Table {
        final Map<String,String> labels=new TreeMap<>(),lookup=new HashMap<>();
        Table(){
            for(String s:Locale.getISOLanguages())add(Locale.forLanguageTag(s),false);
            for(Locale locale:Locale.getAvailableLocales())if(!locale.getLanguage().isEmpty())add(locale,true);
            for(String s:new String[]{"zh-Hans","zh-Hant","yue","fil","haw","eo","pt-BR","en-GB","es-MX","fr-CA","sr-Latn","pa","ug","ga","sw","as","gd","mi","ne","zu","ht","yo","ig","am","ps","km","ur","mr","te","bn","ta","gu","si","fa","th","kn","ha","or","sd","bo","lo","my","jv","la","tl","ar","he","yi","tr","es","ru","hi","uk","id","ko","ja","de","fr","en"})add(Locale.forLanguageTag(s),false);
            lookup.put("mandarin","zh-Hans");lookup.put("chinese","zh-Hans");lookup.put("cantonese","yue");
            lookup.put("simplified chinese","zh-Hans");lookup.put("traditional chinese","zh-Hant");
            lookup.put("brazilian portuguese","pt-BR");lookup.put("farsi","fa");lookup.put("punjabi","pa");
            lookup.put("american english","en-US");lookup.put("british english","en-GB");
        }
        void add(Locale l,boolean region){
            String tag=l.toLanguageTag();
            if(tag.equals("und")||!l.getVariant().isEmpty()||l.hasExtensions()||tag.length()>24)return;
            String en=l.getDisplayName(Locale.ENGLISH),nativeName=l.getDisplayName(l),here=l.getDisplayName();
            if(en.isEmpty())return;
            labels.put(en+(en.equals(nativeName)?"":"  ·  "+nativeName),tag);
            for(String q:new String[]{tag,en,nativeName,here})if(!q.isEmpty()){
                if(region)lookup.putIfAbsent(key(q),tag);
                else lookup.put(key(q),tag);
            }
        }
        String tag(String name){return lookup.getOrDefault(key(name),"");}
    }
    static final class Cache {static final Table TABLE=new Table();}
    static Table table(){return Cache.TABLE;}
    static String tidy(String s){return s.replaceFirst("(?i)[.!?]+$","").trim();}
    static String[] parse(String words){
        String s=words.trim().replaceFirst("^[:：,]\\s*","");
        if(s.isEmpty())return new String[]{"",""};
        Matcher a=LEADING.matcher(s);
        if(a.matches()&&TARGET.matcher(a.group(1).trim()).matches())return new String[]{a.group(2).trim(),a.group(1).trim()};
        Matcher b=TRAILING.matcher(s);
        if(b.matches()&&TARGET.matcher(tidy(b.group(2))).matches()){
            String input=b.group(1).trim(),target=tidy(b.group(2));
            if(!target.isEmpty())return new String[]{input,target};
        }
        String lead=s.replaceFirst("(?i)^(?:to|into|in)\\s+","");
        if(!lead.equals(s)){
            String[] parts=lead.split(" +",5);
            for(int i=Math.min(parts.length,4);i>0;i--){
                String q=tidy(String.join(" ",Arrays.copyOf(parts,i)));
                if(!table().tag(q).isEmpty())return new String[]{String.join(" ",Arrays.copyOfRange(parts,i,parts.length)),q};
            }
        }
        return new String[]{s,""};
    }
    static List<String> split(String s){
        List<String> out=new ArrayList<>();
        int from=0;
        while(from<s.length()){
            int end=Digests.safe(s,Math.min(s.length(),260+from));
            if(end<s.length()){
                int stop=0,space=0;
                for(int p=from+60;p<end;p++){
                    if(".?!。！？؟।\n".indexOf(s.charAt(p))>=0)stop=p+1;
                    if(Character.isWhitespace(s.charAt(p)))space=p;
                }
                if(stop>from+90)end=stop;
                else if(space>from+90)end=space;
            }
            String part=s.substring(from,end).trim();if(!part.isEmpty())out.add(part);
            from=end;
        }
        return out;
    }
}
