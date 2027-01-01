// SPDX-License-Identifier: GPL-3.0-or-later
import art.nu.home.Nu;
import java.io.*;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

public final class RuleCheck {
    public static void main(String[] args)throws Exception{
        Nu compiler=new Nu(new FileInputStream(args[0]));
        Path folder=Paths.get(args[1]);
        int count=0;
        Map<String,String> sources=new HashMap<>();
        try(BufferedReader r=Files.newBufferedReader(Paths.get(args[2]),StandardCharsets.UTF_8)){
            for(String s;(s=r.readLine())!=null;){
                String[] x=s.split("\t",-1);
                if(x.length!=4)throw new AssertionError("case fields");
                String name=x[0];
                if(!sources.containsKey(name)){
                    byte[] src=Files.readAllBytes(folder.resolve(name+".nu"));
                    sources.put(name,new String(src,StandardCharsets.UTF_8));
                }
                Map<String,String> inputs=new HashMap<>();
                for(String pair:x[1].split(",")){
                    String[] kv=pair.split("=");
                    inputs.put(kv[0],kv[1]);
                }
                String text=sources.get(name);
                byte[] typed=compiler.compile(text,inputs);
                byte[] glyphs=compiler.compile(compiler.notation(text,true),inputs);
                byte[] reference=Base64.getDecoder().decode(x[2]);
                if(!Arrays.equals(typed,glyphs)||!Arrays.equals(reference,typed)||
                   !compiler.run(reference).equals(Collections.singletonList(Long.valueOf(x[3]))))
                    throw new AssertionError("Case "+count+" "+name);
                count++;
            }
        }
        if(count!=1472||!sources.keySet().equals(new HashSet<>(Arrays.asList("Engine","Protection","NextCheck","WebScope","Excerpt","Rank"))))throw new AssertionError("Incomplete checks");
        System.out.println("PASS  Home bytecode and symbols agree with desktop, "+count+" decisions");
    }
}
