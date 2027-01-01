// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.text.Normalizer;
import java.util.*;

final class Phrasebook {
    final Machine engine;
    final Map<String,Integer> ids=new HashMap<>(),codes=new HashMap<>();
    final int rows,columns;
    Phrasebook(Nu compiler,String source){
        engine=new Machine(compiler.compile(source));
        List<Object> all=engine.event(0,0,0);
        rows=((Long)all.get(0)).intValue();columns=((Long)all.get(1)).intValue();
        Nu.valid(rows>0&&columns>0&&all.size()==(rows+1)*columns+2,"Invalid phrasebook");
        int at=2;
        for(int i=0;i<columns;i++)codes.put((String)all.get(at++),i);
        for(int i=0;i<rows;i++)for(int j=0;j<columns;j++){
            String k=canonical((String)all.get(at++));
            // Ambiguous expressions use the translator unless the same
            // translation would apply. Keep the primary greeting for shared salutations.
            if(!ids.containsKey(k))ids.put(k,i);
            else if(ids.get(k)!=i&&!(ids.get(k)==0&&i<=3))ids.put(k,-1);
        }
    }
    static String canonical(String text){
        return Normalizer.normalize(text,Normalizer.Form.NFC).toLowerCase(Locale.ROOT).replace('’','\'')
            .replaceAll("^[¿¡]+|[.。!！?？؟;]+$","").replaceAll("[\\s\\p{Z}]+"," ").trim();
    }
    synchronized String translate(String source,String tag){
        if(tag==null||tag.isEmpty()||source.length()>120||tag.contains("Hant")||tag.equals("zh-TW"))return "";
        String lang=Locale.forLanguageTag(tag).getLanguage();
        if(lang.equals("iw"))lang="he";
        if(lang.equals("in"))lang="id";
        Integer dest=codes.get(lang),id=ids.get(canonical(source.trim()));
        if(id==null||id<0||dest==null)return "";
        return (String)engine.event(1,id,dest).get(0);
    }
}
