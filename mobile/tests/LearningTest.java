// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

public final class LearningTest {
    static int checks;
    static String read(String name) throws Exception{return new String(Files.readAllBytes(Paths.get("shared/auku/"+name+".nu")),StandardCharsets.UTF_8);}
    static void same(Object a,Object b){if(!Objects.equals(a,b))throw new AssertionError(a+" != "+b);checks++;}
    public static void main(String[] args)throws Exception{
        Nu compiler=new Nu(new FileInputStream("mobile/assets/tokens.txt"));
        String learn=read("Learn"),rules=read("Personal"),mind=read("Mind");
        String changed=rules.replace("how do you learn","when is rehearsal").replaceFirst("I learn your preferred[^\"\\n]*","Tuesday");
        for(boolean glyph:new boolean[]{false,true}){
            byte[] trained=Learning.compile(compiler,compiler.notation(learn,glyph));
            Learning l=new Learning(new Machine(compiler.compile(compiler.notation(mind,glyph))),mind,trained,
                Learning.compile(compiler,compiler.notation(rules,glyph)));
            same(l.validate(),56);
            same(l.topic("Help me install a compiler"),"Code");
            same(l.topic("HOW can I make something"),"How-to");
            same(l.topic("Why does it do that?"),"Knowledge");
            same(l.topic("Write me a poem"),"Creative");
            same(l.topic("Hello"),"General");
            same(l.plan("How do you learn?",new double[4]).answer.startsWith("I learn"),true);
            same(l.plan("How do you learn something?",new double[4]).answer,"");
            Learning withEdit=new Learning(new Machine(compiler.compile(mind)),mind,trained,Learning.compile(compiler,compiler.notation(changed,glyph)));
            same(withEdit.plan("When is rehearsal?",new double[4]).answer,"Tuesday");
            for(int i=0;i<4;i++){
                double[] initial=new double[4];
                Learning.Prediction p=l.predict("General",initial);same(p.probability[i],.25);
                double[] updated=l.train(initial,i,true);same(initial[i],0.0);
                Learning.Prediction next=l.predict("General",updated);
                same(next.index,i);same(next.probability[i]>p.probability[i],true);
                same(l.predict("General",l.train(initial,i,false)).probability[i]<p.probability[i],true);
                for(int j=0;j<320;j++){
                    updated=l.train(updated,i,true);p=l.predict("General",updated);
                    same(p.index,i);same(p.probability[i]>.25&&p.probability[i]<=1,true);
                    for(double w:updated)same(Math.abs(w)<=4,true);
                }
            }
        }
        for(String invalid:new String[]{"a:\njump a\nhalt\n","call abc\nhalt\nabc:\nret\n","load 2\nprint\nhalt\n",
            "push \"<|special|>\"\nprint\npush \"\"\nprint\nhalt\n","push 6\nprint\npush \"\"\nprint\nhalt\n"}){
            try{
                Learning l=new Learning(new Machine(compiler.compile(mind)),mind,compiler.compile(learn),Learning.compile(compiler,invalid));
                l.validate();throw new AssertionError("Invalid rule accepted");
            }catch(IllegalArgumentException ex){checks++;}
        }
        System.out.println("PASS   On-device feedback, edits, symbol parity, bounded weights and guardrails   "+checks+" checks");
    }
}
