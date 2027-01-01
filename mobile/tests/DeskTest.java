// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
public final class DeskTest {
    static int checks;
    static String read(String name) throws Exception{return new String(Files.readAllBytes(Paths.get(name)),StandardCharsets.UTF_8);}
    static void same(Object a,Object b){if(!a.equals(b))throw new AssertionError(a+" != "+b);checks++;}
    public static void main(String[] args)throws Exception{
        Nu compiler=new Nu(new FileInputStream("mobile/assets/tokens.txt"));
        String src=read("shared/auku/Digest.nu"),net=read("shared/auku/Answer.nu");
        same(Arrays.equals(compiler.compile(src),compiler.compile(compiler.notation(src,true))),true);
        same(Arrays.equals(compiler.compile(net),compiler.compile(compiler.notation(net,true))),true);
        String vocabulary=read("shared/auku/Phrasebook.nu");
        same(Arrays.equals(compiler.compile(vocabulary),compiler.compile(compiler.notation(vocabulary,true))),true);
        Phrasebook phrases=new Phrasebook(compiler,vocabulary);
        same(phrases.rows,25);same(phrases.columns,22);
        same(phrases.translate("  Good morning!","es"),"Buenos días");
        same(phrases.translate("Gracias","fr"),"Merci");
        same(phrases.translate("Спасибо","en-GB"),"Thank you");
        same(phrases.translate("أحتاج إلى مساعدة","es"),"Necesito ayuda");
        same(phrases.translate("Thank you","hi"),"धन्यवाद");
        same(phrases.translate("Good night","zh-Hant"),"");
        same(phrases.translate("Good night","ne"),"");
        same(phrases.translate("Completely new phrase","es"),"");
        for(String tag:phrases.codes.keySet())for(String phrase:new String[]{"Good morning","Goodbye","How are you?","Hello","Water, please","Thank you","How much does it cost?"})
            same(phrases.translate(phrase,tag).length()>0,true);
        Machine policy=new Machine(compiler.compile(net));
        for(long type:new long[]{0,1,2})for(long allowed:new long[]{0,1})for(long personal:new long[]{0,1})
            for(long quick:new long[]{0,1})for(long size:new long[]{0,2,3,44,164,165,240}){
                long next=type==0?0:type==2?(allowed+quick==2?2:1):(allowed==1&&personal==0&&size>=3&&size<=164)?quick==1?2:3:0;
                same(policy.event(type,allowed,personal,quick,size).get(0),next);
            }
        Machine rank=new Machine(compiler.compile(src));
        Digests.Book book=new Digests.Book();
        String[] parts={
            "The winter sky was cold and clear. The observatory opened for the first time in October. A visitor traced the path of a comet across the exhibits.",
            "A meteor shower brought families from across the valley. The team measured the brightness of every meteor against a star chart. They recorded the most active period just before dawn.",
            "At first light the observers compared their records. Their sky map helped the next team choose a better observing site. The observatory would reopen in January."
        };
        for(int i=0;i<parts.length;i++)book.add("Section "+i,parts[i]);
        List<Digests.Pick> choices=Digests.choose(book,3,"",rank);same(choices.size(),3);
        int last=-1;
        for(Digests.Pick p:choices){same(p.location>last,true);same(p.context(book).contains(p.line),true);same(parts[p.index].contains(p.line),true);last=p.location;}
        same(Digests.choose(book,3,"cats",rank).size(),0);
        for(Digests.Pick p:Digests.choose(book,5,"meteor",rank))same(p.line.toLowerCase(Locale.ROOT).contains("meteor"),true);
        ByteArrayOutputStream data=new ByteArrayOutputStream();
        try(DataOutputStream out=new DataOutputStream(data)){book.write(out);}
        Digests.Book copy=Digests.Book.read(new DataInputStream(new ByteArrayInputStream(data.toByteArray())));
        same(copy.count,book.count);same(copy.sections,book.sections);same(copy.titles,book.titles);
        for(String t:new String[]{"La luz de la luna se refleja en un lago. La noche terminó con el canto de un pájaro.","川のそばに木がある。朝には白い鳥が飛んでいく。","我今天在海边发现了一座灯塔。潮水慢慢地退去。","المدينة القديمة تطل على الميناء. ينزل الصيادون إلى البحر عند الفجر."}){
            Digests.Book part=new Digests.Book();part.add("Text",t);same(!Digests.choose(part,3,"",rank).isEmpty(),true);
        }
        for(String[] pair:new String[][]{
            {"Hello to French","Hello","French"},{"into Spanish: This is a book.","This is a book.","Spanish"},
            {"Good morning into Korean","Good morning","Korean"},{"to Japanese Welcome home","Welcome home","Japanese"},
            {"Hello to simplified Chinese","Hello","simplified Chinese"},{"Saludos a todos","Saludos a todos",""},
            {"Don't open my apps in Portuguese","Don't open my apps","Portuguese"}}){
            String[] match=Languages.parse(pair[0]);same(match[0],pair[1]);same(match[1],pair[2]);
        }
        for(String lang:new String[]{"French","Français","Italiano","中文","Arabic","Hindi","Español","Deutsch","Urdu","Russian","日本語","한국어","British English"}){
            String id=Languages.table().tag(lang);if(id.isEmpty())throw new AssertionError("Missing "+lang);checks++;
        }
        same(Languages.table().labels.size()>=150,true);
        StringBuilder text=new StringBuilder();for(int i=0;i<1100;i++)text.append("🌙");
        for(String q:Languages.split(text.toString()))same(q.getBytes("UTF-8").length,q.length()*2);
        Digests.Book big=new Digests.Book();StringBuilder source=new StringBuilder();
        for(int i=0;i<4700;i++)source.append("Field notes for this village show a changing shoreline. Rain from the hills fed the rivers that supply the farms. ");
        for(int i=0;i<5;i++)big.add("Part",source.toString());
        same(big.clipped,true);same(big.count,Digests.CAP);
        long t=System.nanoTime();
        same(!Digests.choose(big,5,"rivers",rank).isEmpty(),true);
        long elapsed=(System.nanoTime()-t)/1000000;
        System.out.println("PASS  "+checks+" checks including local document and routing. "+Languages.table().labels.size()+" language labels, "+big.count+" characters in "+elapsed+" ms.");
    }
}
