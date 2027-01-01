// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.util.*;

/** Private layout overrides. Only opaque component names and the user's own
 * names are saved. A layout can never add a launcher or specify an intent. */
final class Shelves {
    private final Machine policy;
    final List<String> home=new ArrayList<>();
    final int limit;
    int homeColumns=4;
    static String migrate(String id){return id.equals("Auku")?"auku_":id;}
    final LinkedHashMap<String,String> titles=new LinkedHashMap<>();
    final LinkedHashMap<String,String> parent=new LinkedHashMap<>(),moves=new LinkedHashMap<>();
    final Map<String,String> defaults=new LinkedHashMap<>();
    final Map<String,String> origin=new LinkedHashMap<>();
    final Map<String,ArrayList<String>> contents=new LinkedHashMap<>();
    final List<Page> pages=new ArrayList<>();
    int columns,rows;
    static final class Page {
        final String key;
        final List<String> icons;
        final int index,count;
        Page(String name,List<String> items,int number,int total){
            key=name;icons=new ArrayList<>(items);index=number;count=total;
        }
    }
    Shelves(Machine rules,String saved){
        policy=rules;
        limit=((Number)policy.event(4,360,100).get(1)).intValue();
        Nu.valid(limit>=1&&limit<=24,"Unexpected Home capacity");
        List<Object> labels=policy.event(0);
        for(int i=0;i<labels.size();i+=2)defaults.put((String)labels.get(i),(String)labels.get(i+1));
        titles.putAll(defaults);
        if(saved==null||saved.isEmpty()||saved.length()>524288)return;
        try{
            String[] lines=saved.split("\n");
            Nu.valid(lines[0].equals("nu-pages-1"),"Unknown layout");
            for(int i=1;i<lines.length;i++){
                String[] row=lines[i].split("\t",-1);
                Nu.valid(row.length==3,"Invalid layout");
                String k=row[0];
                if(k.equals("home")){
                    String id=migrate(row[1]);
                    Nu.valid(row[2].isEmpty()&&id.length()<=2048&&!id.isEmpty()&&id.indexOf('\r')==-1
                        &&home.size()<limit&&!home.contains(id),"Invalid Home shortcut");
                    home.add(id);
                }else if(k.equals("move")){
                    Nu.valid(row[1].length()<=2048&&!row[1].isEmpty()&&row[1].indexOf('\r')==-1
                        &&titles.containsKey(row[2]),"Unknown shortcut");
                    moves.put(migrate(row[1]),row[2]);
                }else{
                    Nu.valid(defaults.containsKey(k)||k.matches("[pf][0-9]{1,3}"),"Invalid layout key");
                    Nu.valid(titles.size()<140&&name(row[2]).equals(row[2]),"Invalid title");
                    if(k.startsWith("f")){
                        Nu.valid(titles.containsKey(row[1])&&!row[1].startsWith("f"),"Invalid parent");
                        parent.put(k,row[1]);
                    }else Nu.valid(row[1].isEmpty(),"Unexpected parent");
                    titles.put(k,row[2]);
                }
            }
        }catch(IllegalArgumentException ex){
            titles.clear();titles.putAll(defaults);moves.clear();parent.clear();home.clear();
        }
    }
    static String name(String raw){
        String n=raw.replaceAll("[\\p{C}\\p{Z}\\s]+"," ").trim();
        Nu.valid(!n.isEmpty()&&n.codePointCount(0,n.length())<=32,"Enter a name of up to 32 characters.");
        return n;
    }
    String save(){
        StringBuilder s=new StringBuilder("nu-pages-1\n");
        for(String k:titles.keySet()){
            if(!titles.get(k).equals(defaults.get(k))&&!folder(k))
                s.append(k).append("\t\t").append(titles.get(k)).append('\n');
        }
        for(String k:parent.keySet())
            s.append(k).append('\t').append(parent.get(k)).append('\t').append(titles.get(k)).append('\n');
        for(String k:moves.keySet())s.append("move\t").append(k).append('\t').append(moves.get(k)).append('\n');
        for(String k:home)s.append("home\t").append(k).append("\t\n");
        return s.toString();
    }
    void rename(String k,String raw){
        Nu.valid(titles.containsKey(k),"No such page.");
        String v=name(raw);
        for(String p:titles.keySet())Nu.valid(k.equals(p)||!titles.get(p).equalsIgnoreCase(v),"That name is already in use.");
        titles.put(k,v);
    }
    String add(String title,String container){
        Nu.valid(titles.size()<135,"Remove a page or folder first.");
        boolean folder=container!=null;
        if(folder)Nu.valid(titles.containsKey(container)&&!folder(container),"Choose a main page.");
        String stem=folder?"f":"p";
        int i=1;
        while(titles.containsKey(stem+i))i++;
        String id=stem+i;
        titles.put(id,"");
        try{rename(id,title);}catch(IllegalArgumentException ex){titles.remove(id);throw ex;}
        if(folder)parent.put(id,container);
        return id;
    }
    void remove(String k){
        Nu.valid(titles.containsKey(k)&&!defaults.containsKey(k),"Built-in page");
        String target=parent.remove(k);
        titles.remove(k);home.remove(k);
        for(Map.Entry<String,String> e:parent.entrySet())if(e.getValue().equals(k))e.setValue("more");
        for(Iterator<Map.Entry<String,String>> it=moves.entrySet().iterator();it.hasNext();){
            Map.Entry<String,String> e=it.next();
            if(e.getValue().equals(k)){if(target==null)it.remove();else e.setValue(target);}
        }
    }
    void pin(String id){
        Nu.valid(id!=null&&(origin.containsKey(id)||folder(id)),"This shortcut is no longer available.");
        if(home.contains(id))return;
        Nu.valid(home.size()<limit,"Remove a Home shortcut first.");
        home.add(id);
    }
    void shift(String id,int by){
        int from=home.indexOf(id);
        Nu.valid(from>=0,"Select a Home shortcut.");
        int to=((Number)policy.event(5,from,Math.max(-24,Math.min(24,by)),home.size()).get(0)).intValue();
        home.remove(from);home.add(to,id);
    }
    boolean folder(String key){return parent.containsKey(key);}
    String group(String key){return parent.getOrDefault(key,key);}
    void place(String id,String destination){
        Nu.valid(titles.containsKey(destination),"Missing page");
        if(folder(id)){
            Nu.valid(!folder(destination),"Choose a main page.");parent.put(id,destination);
        }else{
            Nu.valid(origin.containsKey(id),"Shortcut is unavailable.");
            moves.remove(id);moves.put(id,destination);
        }
    }
    String where(String id){return parent.getOrDefault(id,moves.getOrDefault(id,origin.get(id)));}
    String classify(String pkg,boolean game,int category){
        return (String)policy.event(1,game?1:0,pkg,category).get(0);
    }
    void arrange(int width,int height,int font){
        contents.clear();pages.clear();
        homeColumns=((Number)policy.event(4,Math.max(width,1),font).get(0)).intValue();
        for(Iterator<String> it=home.iterator();it.hasNext();){
            String key=it.next();
            if(!origin.containsKey(key)&&!folder(key))it.remove();
        }
        for(String k:titles.keySet())contents.put(k,new ArrayList<>());
        for(String id:parent.keySet())contents.get(parent.get(id)).add(id);
        for(String id:moves.keySet())if(origin.containsKey(id))contents.get(moves.get(id)).add(id);
        for(String id:origin.keySet())if(!moves.containsKey(id))contents.get(origin.get(id)).add(id);
        List<Object> size=policy.event(2,Math.max(1,width),Math.max(1,height),font);
        columns=((Number)size.get(0)).intValue();
        rows=((Number)size.get(1)).intValue();
        for(String k:titles.keySet()){
            if(folder(k))continue;
            List<String> ids=contents.get(k);
            if(ids.isEmpty()&&defaults.containsKey(k))continue;
            // Keep individual event output below the VM's fixed print budget.
            if(ids.size()>1800){
                int per=columns*rows;
                for(int j=0;j<ids.size();j+=per)
                    pages.add(new Page(k,ids.subList(j,Math.min(j+per,ids.size())),j/per,(ids.size()+per-1)/per));
                continue;
            }
            List<Object> ranges=policy.event(3,ids.size(),columns*rows);
            for(int j=0;j<ranges.size();j+=2){
                int a=((Number)ranges.get(j)).intValue(),b=((Number)ranges.get(j+1)).intValue();
                pages.add(new Page(k,ids.subList(a,b),j/2,ranges.size()/2));
            }
        }
    }
    int find(String key,String child){
        String target=group(key);int first=0;
        for(int i=0;i<pages.size();i++){
            Page page=pages.get(i);
            if(page.key.equals(target)){
                if(first==0)first=i+1;
                if(page.icons.contains(folder(key)?key:child))return i+1;
            }
        }
        return first;
    }
}
