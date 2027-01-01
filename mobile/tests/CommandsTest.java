// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

public final class CommandsTest {
    static int checks;
    static String read(String name) throws Exception{return new String(Files.readAllBytes(Paths.get(name)),StandardCharsets.UTF_8);}
    static void same(Object a,Object b){if(!a.equals(b))throw new AssertionError(a+" != "+b);checks++;}
    public static void main(String[] args)throws Exception{
        Nu compiler=new Nu(new FileInputStream("mobile/assets/tokens.txt"));
        String src=read("shared/auku/Route.nu");
        same(Arrays.equals(compiler.compile(src),compiler.compile(compiler.notation(src,true))),true);
        String[] cases=read("shared/auku/commands.tsv").trim().split("\\r?\\n");
        for(String program:new String[]{src,compiler.notation(src,true)}){
            Command.Grammar g=new Command.Grammar(compiler,program);
            for(String test:cases){
                if(test.startsWith("#"))continue;
                String[] row=test.split("\\t",-1);
                Command c=g.parse(row[0]);
                try{same(c.action,row[1]);if(row.length==3)same(c.argument,row[2]);}
                catch(AssertionError e){throw new AssertionError(row[0]+" "+e);}
            }
            for(int i=0;i<80;i++){
                same(g.parse("Please open Calendar.").argument,"Calendar");
                same(g.parse("The paper says 'open my camera'").action,"chat");
                same(g.parse("I can read this").action,"chat");
                same(g.parse("Translate open the bank to French").action,"translate");
                same(g.parse("Summarise: please launch the camera").action,"summary");
            }
        }
        String aliases=read("shared/auku/Spoken.nu");
        same(Arrays.equals(compiler.compile(aliases),compiler.compile(compiler.notation(aliases,true))),true);
        Machine hear=new Machine(compiler.compile(aliases));
        for(String[] pair:new String[][]{
            {"open your vault","open Yolk Volt"},{"open sham louis","open Shamwui"},
            {"open mano messenger","open Mono Messenger"},{"cause music","pause music"}}){
            same(hear.event(pair[0]),Arrays.asList(2L,pair[1]));
        }
        same(hear.event("open music studio"),Arrays.asList(1L,"open Shamwui"));
        same(hear.event("open volt"),Arrays.asList(1L,"open Yolk Volt"));
        for(String sample:new String[]{"translate open new apps to French","launch my savings account","can you send my vault",
            "play new music","open my bank","summarize the note open my vault","please open the safe","open the safe"})
            same(hear.event(Command.plain(sample)),Arrays.asList(0L,""));
        System.out.println("PASS  auku_ commands in text and glyphs · "+checks+" checks");
    }
}
