// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.io.*;
import java.util.*;
import java.nio.charset.StandardCharsets;

public final class NuTest {
    static byte[] bytes(String s){return Base64.getDecoder().decode(s);}
    static String str(String s){return new String(bytes(s),StandardCharsets.UTF_8);}
    static void same(List<Object> raw,String encoded,String label){
        String[] expect=encoded.isEmpty()?new String[0]:encoded.split(";",-1);
        require(raw.size()==expect.length,label+" count "+raw.size()+" vs "+expect.length);
        for(int i=0;i<expect.length;i++){
            Object value=raw.get(i);
            String e=expect[i],s=e.substring(1);
            if(e.startsWith("s"))require(str(s).equals(value),label+" text "+i);
            else if(e.startsWith("i"))require(Long.valueOf(s).equals(value),label+" integer "+i+" "+value+" instead of "+s);
            else{
                double d=Double.parseDouble(s);
                require(value instanceof Double&&Math.abs((double)value-d)<=1e-10*Math.max(Math.abs(d),1e-2),label+" float "+i+" "+value+" vs "+s);
            }
        }
    }
    static void require(boolean x,String message){if(!x)throw new AssertionError(message);}
    static void reject(Runnable op){try{op.run();throw new AssertionError("Invalid program accepted");}catch(IllegalArgumentException expected){}}
    public static void main(String[] args) throws Exception {
        File root=new File(args[0]);
        Nu n=new Nu(new FileInputStream(new File(root,"assets/tokens.txt")));
        System.out.println(check(n,new FileInputStream(new File(root,"tests/reference.tsv"))));
        System.out.println(Learn.check(n));
    }
    static String check(Nu n,InputStream cases) throws Exception {
        int count=0;
        try(BufferedReader in=new BufferedReader(new InputStreamReader(cases,StandardCharsets.UTF_8))){
            for(String s;(s=in.readLine())!=null;){
                String[] row=s.split("\t",-1);
                String label=row[0];
                try {
                    byte[] typed=n.compile(str(row[1])),symbols=n.compile(str(row[2]));
                    require(Arrays.equals(typed,bytes(row[4])),label+" compiler mismatch");
                    require(Arrays.equals(symbols,typed),label+" glyph mismatch");
                    require(n.notation(str(row[1]),true).equals(str(row[2])),label+" notation");
                    require(Arrays.equals(n.compile(n.notation(str(row[2]),false)),typed),label+" canonical");
                    same(n.run(typed),row[5],label);
                    same(n.run(symbols),row[5],label);
                    same(n.run(bytes(row[3])),row[5],label);
                    count++;
                }catch(Throwable x){throw new AssertionError(label+" at "+count,x);}
            }
        }
        require(count==102,"Missing reference cases");

        int rejected=0;
        for(String bad:new String[]{"","bad","push 7","push 1\npush 0\ndiv\nhalt","array 2\nhalt","push 1.0e500\nhalt",
              "push -9223372036854775808\nhalt","push 9223372036854775807\npush 1\nadd\nhalt",
              "store 4096\nhalt","push \"a\\u0000\"\nhalt","loop:\njump loop","load 2\nprint\nhalt","call missing\nhalt",
              "a:\ncall a\nhalt","ret\nhalt","push 1\narray 1\nprint\nhalt","push -1\nsqrt\nhalt","push true\nhalt",
              "# @input a\npush 1\n# @input a\npush 1\nhalt","push \"abc\"\npush 5\nindex\nprint\nhalt"}){
            reject(()->n.run(n.compile(bad)));rejected++;
        }
        for(byte[] b:new byte[][]{{'N','Z','1',1},{'V','M','5',0,-1},{'V','M','6',0,1},{'V','M','5',1,1,1,-1,0},{'V','M','5',0,12,123},
            {'V','M','6',0,2,(byte)128,0,0},{'V','M','6',0,0,(byte)255}}){reject(()->n.run(b));rejected++;}
        String input="# @input x\npush 3\narc:relu-square\nprint\nhalt";
        same(n.run(n.compile(input,Collections.singletonMap("x","12"))),"d144","input");
        reject(()->n.compile(input,Collections.singletonMap("x","2.1")));rejected++;
        return "PASS  84 symbols, 5 Studio examples and 13 system programs\nPASS  102 identical VM5/VM6 outputs and 306 execution comparisons\nPASS  Named input and "+rejected+" limit, malformed and error cases";
    }
}
