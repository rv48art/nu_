// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

public final class RoutineTest {
    static int checks;
    static String read(String name) throws Exception{return new String(Files.readAllBytes(Paths.get(name)),StandardCharsets.UTF_8);}
    static void same(Object a,Object b){if(!b.equals(a))throw new AssertionError(a+" != "+b);checks++;}
    static void invalid(Runnable job){try{job.run();}catch(IllegalArgumentException ok){checks++;return;}throw new AssertionError("Accepted invalid input");}
    static void sample(RoutinePlan p,String text,String... expected){
        RoutinePlan.Program v=p.build(text,false);
        same(v.steps.size(),expected.length);
        for(int i=0;i<expected.length;i++)same(v.steps.get(i).line(),expected[i]);
        String glyph=p.compiler.notation(v.source,true);
        same(Arrays.equals(p.compile(glyph).code,v.code),true);
        same(p.compile(p.compiler.notation(glyph,false)).steps.size(),expected.length);
    }
    public static void main(String[] args)throws Exception{
        Nu compiler=new Nu(new FileInputStream("mobile/assets/tokens.txt"));
        String src=read("shared/auku/Routines.nu");
        same(Arrays.equals(compiler.compile(src),compiler.compile(compiler.notation(src,true))),true);
        for(String source:new String[]{src,compiler.notation(src,true)}){
            RoutinePlan p=new RoutinePlan(compiler,new Machine(compiler.compile(source)));
            same(p.verbs.size(),19);
            sample(p,"Open news then play Oidar then navigate to ?","news","oidar","maps ?");
            sample(p,"Share text ?","share ?");
            sample(p,"Play Oidar then start a 20 minute timer then open nu_ Guard","oidar","timer 1200","open nu_ Guard");
            sample(p,"open my music, then start a 20-minute timer","open Oidar","timer 1200");
            sample(p,"start a twenty minute timer then open Camera","timer 1200","open Camera");
            sample(p,"Set a timer for one hour and two minutes then open Mono","timer 3720","open Mono");
            sample(p,"play oidar then timer 25 min then navigate to Kings Cross","oidar","timer 1500","maps Kings Cross");
            sample(p,"open the camera and then set alarm for 7:30 pm","open camera","alarm 19:30");
            sample(p,"set an alarm for seven thirty am and open Calendar","alarm 07:30","open Calendar");
            sample(p,"play indie on Oidar then pause music then resume music","oidar indie","media pause","media resume");
            sample(p,"play rv48 then next track then previous song then stop music","oidar","media next","media previous","media stop");
            sample(p,"draft a text saying “Meet me now, then go.”","sms Meet me now, then go.");
            sample(p,"save a note Check A & B!\nshare text More photos\nemail draft Hi.","note Check A & B!","share More photos","email Hi.");
            sample(p,"dial +44 000 000 0000\ndraft an email Monday\ncalendar event Training","dial +440000000000","email Monday","calendar Training");
            sample(p,"bluetooth then wifi then cast then open sound settings","panel bluetooth","panel wifi","panel cast","panel volume");
            sample(p,"open news then show time then show text Ready","news","time","show Ready");
            sample(p,"timer 1h20m30s","timer 4830");
            sample(p,"Timer for half an hour","timer 1800");
            sample(p,"start a thirty-five minute timer","timer 2100");
            sample(p,"wake me up at noon","alarm 12:00");
            sample(p,"play music by RV48","song RV48");
            sample(p,"search the web for Saturn","search Saturn");
            sample(p,"note Δ тест 東京\"a\"\\print!","note Δ тест 東京\"a\"\\print!");
            Set<String> names=Collections.singleton("focus");
            RoutinePlan.Draft b=p.route("auku_, build a routine called Focus to play Oidar then start a 20 minute timer.",names);
            same(b.decision,"draft");same(b.title,"Focus");same(b.body,"play Oidar then start a 20 minute timer.");
            same(p.route("run my focus",names).decision,"saved");
            same(p.route("routines",names).decision,"list");
            same(p.route("open Camera then open music",names).decision,"build");
            same(p.route("set a timer for five minutes",names).decision,"build");
            for(String ask:new String[]{"open Camera","Please open Mono","why is time short?","summarise: open a bank then dial 111","I was told to open Maps and send hello","research timers then open clock","translate play then stop to Spanish","write code for a game","play music","latest news","other ai","how do I learn?","I read 'run focus'","run the code","search web for Oidar","learn how to open radio"}){
                same(p.route(ask,names).decision,"pass");
            }
            for(String x:new String[]{"","send sms Hello","timer 0 seconds","timer 24 hours","timer -1 min","timer 2.5 seconds","alarm 24:00","alarm 7","alarm 9:60","alarm 0:30 am","dial *123#","dial 1;2","dial 123,4","share","open https://example.com","open A then delete files","open A and send money","pay a bill","note hello\nrun powershell","note \u202eabc","news then news then news then news then news then news then news then news then news","note \"abc","open A then ","open","play music then call 911","shortcut Some shortcut","note test\rprint","purchase coffee"}){
                try{invalid(()->p.build(x,false));}catch(AssertionError e){throw new AssertionError("Invalid phrase "+x,e);}
            }
            for(String x:new String[]{"push \"timer 0\"\nprint\nhalt","push \"open abc\\nprint\"\nprint\nhalt","push \"note click\\u0000\"\nprint\nhalt","push \"shell run\"\nprint\nhalt","push \"dial **#\"\nprint\nhalt","push \"timer 99999\"\nprint\nhalt","push \"news\"\nprint\nhalt\npush 1","push \"news\"\nprint","halt","push 21\nprint\nhalt","push \"show hello\"\nprint\njump here\nhalt","push \"alarm 7:30\"\nprint\nhalt","push \"oidar \"\nprint\nhalt","push \"note hello\"\nprint\npush \"stop blah\"\nprint\nhalt"}){
                invalid(()->p.compile(x));
            }
            same(p.build("1. play oidar\n2. timer 15 minutes\n3. open Camera",true).steps.size(),3);
            int i=0;
            for(RoutinePlan.Action verb:p.verbs){
                same(p.decide(2,i,0,0,2,1),"reject");
                same(p.decide(2,i,20,1,2,1),verb.mode);
                same(p.decide(2,i,321,1,2,1),"reject");
                same(p.decide(2,i++,4,1,9,1),"reject");
                for(int mask=0;mask<64;mask++)for(int age:new int[]{0,900,901}){
                    boolean fg=(mask&1)>0,unlocked=(mask&2)>0,approved=(mask&4)>0,stop=(mask&8)>0,ok=(mask&16)>0,tap=(mask&32)>0;
                    String actual=p.gate(fg,unlocked,approved,stop,0,3,verb.mode,ok,tap,age);
                    String wanted=stop||age>900?"stop":!fg||!unlocked?"pause":!approved?"preview":!ok?"unavailable":
                        !tap&&(verb.mode.equals("handoff")||verb.mode.equals("shortcut"))?"review":"dispatch";
                    same(actual,wanted);
                }
            }
            for(int j=1;j<=86399;j+=113){
                same(RoutinePlan.seconds(j+" seconds"),j);
                same(RoutinePlan.seconds(RoutinePlan.duration(j)),j);
            }
            for(int j=0;j<1440;j+=7){
                String t=String.format(Locale.ROOT,"%02d:%02d",j/60,j%60);
                same(RoutinePlan.clock(t),t);
                same(p.validate("alarm",t,1).arg,t);
            }
        }
        System.out.println("PASS "+checks+" routine compiler, grammar, round-trip and permission gate checks");
    }
}
