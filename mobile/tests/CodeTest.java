// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

public final class CodeTest {
    static int checks,examples;
    static Nu n;
    static Translator t;
    static Path folder;
    static String read(String name) throws Exception{return new String(Files.readAllBytes(Paths.get(name)),StandardCharsets.UTF_8);}
    static void same(Object a,Object b){if(!Objects.equals(a,b))throw new AssertionError(a+" != "+b);checks++;}
    static void file(String stem,String value)throws Exception{
        Files.write(folder.resolve(stem),value.getBytes(StandardCharsets.UTF_8));
    }
    static Machine program(String key)throws Exception{
        String text=read("shared/auku/"+key+".nu");
        byte[] code=n.compile(text);
        same(Arrays.equals(code,n.compile(n.notation(text,true))),true);
        return new Machine(code);
    }
    static void program(int lang,String input,String wanted)throws Exception{
        int id=++examples;
        try{
            Translator.Result r=t.convert(lang,0,input);
            List<Object> out=n.run(r.code);
            same(n.run(r.packed),out);
            StringBuilder v=new StringBuilder();for(Object o:out)v.append(o).append('\n');
            if(wanted!=null)same(v.toString().trim(),wanted);
            Translator.Result alt=t.convert(0,1,r.text);
            same(t.convert(1,0,alt.text).text,r.text);same(n.run(alt.code),out);
            file(id+".nu",r.text);file(id+".nums",v.toString());file(id+".nus",alt.text);
            for(int i=2;i<=3;i++){
                Translator.Result a=t.convert(0,i,r.text),b=t.convert(1,i,alt.text);
                same(a.text,b.text);
                file(id+Translator.EXT[i],a.text);
            }
            if(lang>1)file(id+".original"+Translator.EXT[lang],input);
        }catch(Exception|AssertionError ex){throw new AssertionError("Fixture "+id+"\n"+input,ex);}
    }
    static void reject(int lang,String input,String message){
        try{t.convert(lang,0,input);throw new AssertionError("Accepted "+input);}
        catch(IllegalArgumentException ex){
            if(!ex.getMessage().contains(message))throw new AssertionError(ex.getMessage()+" missing "+message);
            checks++;
        }
    }
    public static void main(String[] args)throws Exception{
        folder=Paths.get(args[0]);Files.createDirectories(folder);
        n=new Nu(new FileInputStream("mobile/assets/tokens.txt"));
        t=new Translator(n,program("Translate"),program("Write"),read("shared/auku/Write.nu"));
        Machine core=program("auku_");
        Command.Grammar g=new Command.Grammar(n,read("shared/auku/Route.nu"));
        for(String row:new String[]{
            "play yolk volt|volt","open settings|open","what time is it?|clock","Hello!|chat",
            "auku_, open pages|pages","Hey auku_ open pages|pages","auku underscore open pages|pages","my auku_|profile","Can you help me write code?|code","Write some Python|write-code",
            "Convert Python to nu_|convert-code","Translate code to nu_|convert-code","Translate my code from nu_|convert-code",
            "Translate good night into German|translate","Summarize my code|summary","Explain this code|explain-code",
            "Debug my Python program|fix-code","Write a program for squares|write-code","write code for Fibonacci|write-code",
            "Search the web for paper|web","text hello|decline","connect to my car|bluetooth","Organise apps|pages"}){
            String[] v=row.split("\\|");
            Command a=g.parse(v[0]);
            same(core.event(0,a.phrase,a.action).get(0),v[1]);
        }
        same(core.event(1,"nushamwui").get(0),"shamwui");
        same(core.event(1,"guardx").get(0),"find");
        same(core.event(2).size(),30);
        same(core.event(2).get(0),"routines");
        same(core.event(0,"open oidar","chat").get(0),"oidar");
        same(core.event(0,"open radio","open").get(0),"oidar");
        same(core.event(0,"news today","chat").get(0),"news");
        same(core.event(0,"ask another ai","chat").get(0),"peers");same(core.event(5).size(),27);
        same(core.event(5).get(24),"routines");
        for(int i=0;i<1001;i++)for(int j=0;j<2;j++)same(core.event(4,i*1000,j).get(0),i<(j==1?720:650)?1L:0L);
        same(core.event(3,0,45,1).get(0),"review");same(core.event(3,0,45,0).get(0),"accept");
        same(core.event(3,1,345,0).get(0),"review");
        List<Object> list=t.examples();same(list.size(),18);
        for(int i=0;i<list.size();i++){
            List<Object> a=t.draft("",i);same(a.get(0),list.get(i));program(0,(String)a.get(1),null);
        }
        same(t.draft("Write code for the first 12 Fibonacci numbers").get(0),"Fibonacci");
        same(t.draft("factorial of 21").get(1),"");
        same(t.draft("some unrelated request").get(0),"");
        for(String[] pair:new String[][]{
            {"Write nu_ code to print 12 plus 7","19"},{"sum of -17 and -5","-22"},
            {"subtract 3 from 10","7"},{"print 12-4","8"},{"multiply 12 by 7","84"},
            {"Please write nu_ code to print 34 × −2.","-68"},{"divide 5 by 2","2.5"},
            {"007÷2","3.5"},{"-21 - -6","-15"},{"34 x -7","-238"}}){
            List<Object> draft=t.draft(pair[0]);
            program(0,(String)draft.get(1),pair[1]);
        }
        // Exercise the same argument left by Route.nu that Coder.request forwards.
        for(String[] pair:new String[][]{
            {"Write nu_ code to print 12 plus 7","19"},
            {"Please write code for 18 minus 3","15"},
            {"Write a program that prints the sum of 12 and -7","5"},
            {"Hey auku_ write code to multiply 2 by 3","6"},
            {"Write nu_ code to divide 5 by 2","2.5"}}){
            Command command=g.parse(pair[0]);
            same(core.event(0,command.phrase,command.action).get(0),"write-code");
            String request=command.argument.trim().isEmpty()?pair[0]:command.argument.trim();
            List<Object> out=t.draft(request);
            if(out.get(0).equals(""))throw new AssertionError("Missing local route "+request);
            program(0,(String)out.get(1),pair[1]);
        }
        same(t.draft("Write code for 4 / 0").get(1),"");
        same(t.draft("divide 3 by -0").get(2),"Choose a nonzero divisor.");
        for(String bad:new String[]{"4+2\nhalt","12+2;run","12345678 + 3","3.9 + 1","5 + 2 open mail",
                   "x","2-1+3","2/4/2","add 4 and 5 then open email"})same(Translator.arithmetic(bad)==null,true);
        program(2,"total = 0\nfor i in range(1, 6):\n    total += i * i\nprint(total)\n","55");
        program(2,"def cube(n):\n    return n * n * n\nprint(cube(4))\n","64");
        program(2,"print('a#b: ; \" 🌗')\nprint(\"hi\" + \" # \")\n","a#b: ; \" 🌗\nhi #");
        program(2,"items = [5, 2, 8]\nitems[1] = 3\nprint(sum(items))\nprint(items[-1])\nprint(len(items))","16.0\n8\n3");
        program(2,"x = 0\nwhile x < 5:\n    if x % 2 == 0:\n        print(x)\n    else:\n        print(-x)\n    x += 1\n","0\n-1\n2\n-3\n4");
        program(2,"for i in range(7, 0, -2):\n    print(i)","7\n5\n3\n1");
        program(2,"import math\nprint(math.sqrt(81))\nprint(math.sin(0))\nprint(abs(-3))\nprint(-5 // 2)\nprint(-5 % 2)\nprint(7 / 2)","9.0\n0.0\n3\n-3\n1\n3.5");
        program(2,"print('a' == 'b')\nprint(3 < 4)\nprint(2 ** 2)\nprint(1 + 2 * 3)\n","False\nTrue\n4\n7");
        program(2,"for i in range(3):\n    for j in range(2):\n        print(i+j)\n","0\n1\n1\n2\n2\n3");
        program(2,"n = 0\nwhile True:\n    n += 1\n    if n > 3:\n        break\n    print(n)\n","1\n2\n3");
        program(3,"const a = 12; let b = 4; console.log(a / b); console.log(a !== b);","3.0\ntrue");
        program(3,"let t=0; for(let i=1;i<=5;i++){ t += i*i; } console.log(t);","55");
        program(3,"let x=2; if(x===2){console.log('yes');}else{console.log('no');}","yes");
        program(3,"function twice(x) { return x * 2; } console.log(twice(12));","24");
        program(3,"const a = [3, 5, 7]; a[1] = 4; console.log(a[1]); console.log(a.length);","4\n3");
        program(3,"console.log(-7 % 3);console.log(7 % -3);console.log(6 % -3);","-1\n1\n0");
        program(3,"let x = 1; while (x <= 3) {console.log(x);x++;}","1\n2\n3");
        program(0,"push -3\narc:relu-square\nprint\npush 4\narc:square-sqrt\nprint\nhalt\n","0.0\n4.0");
        program(0,"push 5\npush 1\npush 2\narray 3\narray_variance\nprint\nhalt\n",null);
        program(0,"push 1\npush 2\npush 3\narray 3\nsoftmax\npush 1\nindex\nprint\nhalt\n",null);
        program(0,"push 3\npush 4\npush 0\narray 3\nnormalize3\npush 0\nindex\nprint\nhalt\n","0.6");
        program(0,"push 1\npush 0\npush 0\narray 3\npush 0\npush 1\npush 0\narray 3\ncross3\npush 2\nindex\nprint\nhalt\n","1.0");
        program(0,"push 2\npush 3\narray 2\narray 1\npush 4\narray 1\npush 5\narray 1\narray 2\nmatmul\ntranspose\npush 0\nindex\npush 0\nindex\nprint\nhalt\n","23.0");
        program(0,"push 4\npush 5\ncall plus\nprint\nhalt\nplus:\nstore 0\nload 0\nadd\nret\n","9");
        program(0,"push 7\nstore 0\nload 0\npush 6\nstore 0\nprint\nload 0\nprint\nhalt\n","7\n6");
        program(0,"push \"rain ☂️🌕\"\nlen\nprint\nhalt\n","8");
        program(0,"# @input a\npush 12\nsquare\nprint\nhalt\n","144");
        reject(2,"import subprocess\nprint(2)","Line 1");reject(2,"x = 2\nprint(open('x'))","Line 2");
        reject(2,"print('abc' + 1)","Line 1");reject(2,"print([i for i in range(3)])","Line 1");
        reject(2,"if True:\nprint(1)","Line 1");reject(2,"print(unknown)","Line 1");
        reject(2,"print(2 ** 3)","Line 1");reject(2,"for i in range(1, 20, 0):\n    print(i)","Line 1");
        reject(3,"console.log(process.env)","Line 1");reject(3,"const x=2;\nx=3;","Line 2");
        reject(3,"let a = 7; console.log(\u0060value\u0060)","Line 1");
        reject(3,"fetch('https://invalid')","Line 1");
        reject(2,"print("+String.join("",Collections.nCopies(300,"("))+"1)","Line 1");
        reject(2,String.join("",Collections.nCopies(65000,"x")),"64,000");
        file("count.txt",""+examples);
        System.out.println("PASS   auku_ controller, coding and glyphs   "+checks+" checks, "+examples+" executable fixtures");
    }
}
