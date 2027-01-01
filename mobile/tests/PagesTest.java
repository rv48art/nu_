// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

public final class PagesTest {
    static int checks;
    static void same(Object a,Object b){if(!Objects.equals(a,b))throw new AssertionError(a+" != "+b);checks++;}
    public static void main(String[] args)throws Exception{
        Nu compiler=new Nu(new FileInputStream("mobile/assets/tokens.txt"));
        String src=new String(Files.readAllBytes(Paths.get("shared/auku/Pages.nu")),StandardCharsets.UTF_8);
        byte[] code=compiler.compile(src);
        same(Arrays.equals(code,compiler.compile(compiler.notation(src,true))),true);
        Machine m=new Machine(code);
        Shelves g=new Shelves(m,"");
        same(g.classify("art.nu.shamwui",false,-1),"nu");
        same(g.classify("art.nu.globe",true,0),"games");
        same(g.classify("org.example",false,4),"social");
        same(g.classify("com.android.chrome",false,1),"daily");
        same(g.classify("org.example",false,1),"play");
        same(g.classify("org.example",false,-1),"more");
        String page=g.add("  Weekend   music   ",null);
        same(g.titles.get(page),"Weekend music");
        String folder=g.add("Beats",page);
        try{g.add("Beats","daily");throw new AssertionError();}catch(IllegalArgumentException ex){}
        same(g.titles.size(),9);
        g.rename(folder,"Audio 🎶");
        try{g.add("Other",folder);throw new AssertionError();}catch(IllegalArgumentException ex){}
        for(int i=0;i<515;i++){
            String id="sample/.Item"+i;
            g.origin.put(id,g.classify("sample",i%7==0,i%9-1));
            if(i%6==0)g.place(id,folder);
            else if(i%11==0)g.place(id,page);
        }
        for(int width:new int[]{220,286,340,399,600})for(int height:new int[]{70,200,312,434,712})for(int font:new int[]{85,100,165,200}){
            g.arrange(width,height,font);
            same(g.columns>=2&&g.columns<=6,true);same(g.rows>=1&&g.rows<=6,true);
            if(width==340&&height==434&&font==100){same(g.columns,4);same(g.rows,4);}
            Set<String> seen=new HashSet<>();
            for(Shelves.Page sheet:g.pages){
                same(sheet.icons.size()<=g.columns*g.rows,true);
                for(String id:sheet.icons){
                    same(seen.add(id),true);
                    if(g.folder(id))for(String shortcut:g.contents.get(id))same(seen.add(shortcut),true);
                }
            }
            seen.remove(folder);same(seen,g.origin.keySet());
        }
        String saved=g.save();
        Shelves r=new Shelves(m,saved);
        same(r.save(),saved);same(r.parent,g.parent);same(r.moves,g.moves);
        r.origin.putAll(g.origin);
        r.arrange(350,380,100);
        same(r.find(folder,"sample/.Item0"),r.find(page,folder));
        r.place(folder,"games");r.arrange(350,380,100);
        same(r.find(folder,null),r.find("games",folder));
        r.remove(folder);
        same(r.where("sample/.Item0"),"games");
        r.remove(page);same(r.where("sample/.Item11"),r.origin.get("sample/.Item11"));
        same(new Shelves(m,saved+"move\tx\tbad\n").moves.size(),0);
        r.origin.clear();r.origin.put("one","games");r.arrange(300,300,100);
        same(r.pages.size(),1);same(r.pages.get(0).icons.get(0),"one");
        String blank=r.add("New",null);r.arrange(240,260,100);
        same(r.pages.size(),2);same(r.find(blank,""),2);
        Shelves home=new Shelves(m,"");
        for(int i=0;i<16;i++)home.origin.put("demo/"+i,"games");
        home.origin.put("auku_","nu");
        home.arrange(359,480,100);same(home.homeColumns,4);same(home.limit,12);
        for(int i=0;i<home.limit;i++)home.pin("demo/"+i);
        home.pin("demo/4");same(home.home.size(),12);
        try{home.pin("demo/13");throw new AssertionError("Over capacity");}catch(IllegalArgumentException ok){checks++;}
        try{home.pin("unavailable");throw new AssertionError("Bad app");}catch(IllegalArgumentException ok){checks++;}
        home.shift("demo/5",-6);same(home.home.get(0),"demo/5");
        home.shift("demo/5",1);same(home.home.get(1),"demo/5");
        home.shift("demo/5",21);same(home.home.get(11),"demo/5");
        home.home.remove(11);
        String top=home.add("Listen","nu");home.pin(top);
        Shelves copy=new Shelves(m,home.save());copy.origin.putAll(home.origin);copy.arrange(300,300,155);
        same(copy.homeColumns,2);same(copy.home,home.home);same(copy.home.get(11),top);
        same(copy.contents.get("games").size(),16);
        copy.remove(top);same(copy.home.size(),11);
        copy.origin.remove("demo/1");copy.arrange(360,480,100);
        same(copy.home.size(),10);same(copy.home.contains("demo/1"),false);
        same(new Shelves(m,"nu-pages-1\nmove\tAuku\tdaily\n").where("auku_"),"daily");
        System.out.println("PASS   Android pages, private layout and symbol parity   "+checks+" checks");
    }
}
