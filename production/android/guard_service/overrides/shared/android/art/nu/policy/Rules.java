// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.policy;
import android.content.Context;
import art.nu.home.Nu;
import java.io.*;
import java.util.*;

/** Compile and run bundled nu_ programs. Bind typed integer inputs only.
 * No downloaded policy, script, operator, prompt, output path or command is evaluated. */
public final class Rules {
    private static volatile Nu compiler;
    private static final Map<String,String> sources=new HashMap<>();
    private Rules(){}
    public static synchronized int evaluate(Context context,String name,Object... pairs)throws IOException{
        if(!Arrays.asList("Protection","Engine","NextCheck","WebScope","Excerpt","Vpn","ScanPower","PackageScope","FileIntegrity","FactoryName","Release","Database").contains(name)||pairs.length%2!=0)
            throw new IOException("Unknown policy");
        try{
            if(compiler==null)compiler=new Nu(context.getAssets().open("tokens.txt"));
            String src=sources.get(name);
            if(src==null){
                try(InputStream f=context.getAssets().open("policies/"+name+".nu")){
                    ByteArrayOutputStream data=new ByteArrayOutputStream();
                    byte[] buf=new byte[2048];int n;
                    while((n=f.read(buf))!=-1){if(data.size()+n>16384)throw new IOException("Policy size");data.write(buf,0,n);}
                    src=data.toString("UTF-8");
                }
                sources.put(name,src);
            }
            Map<String,String> input=new HashMap<>();
            for(int i=0;i<pairs.length;i+=2){
                String k=(String)pairs[i];
                Object v=pairs[i+1];
                if(v instanceof Boolean)v=(Boolean)v?1:0;
                if(!(v instanceof Integer||v instanceof Long)||input.put(k,v.toString())!=null)throw new IOException("Invalid policy value");
            }
            int expected=name.equals("FactoryName")?2:name.equals("Protection")||name.equals("Engine")?5:(name.equals("WebScope")||name.equals("Excerpt")||name.equals("Vpn")||name.equals("ScanPower")||name.equals("PackageScope")||name.equals("FileIntegrity")||name.equals("Release")||name.equals("Database"))?4:6;
            if(input.size()!=expected)throw new IOException("Missing rule input");
            List<Object> out=compiler.run(compiler.compile(src,input));
            if(out.size()!=1||!(out.get(0) instanceof Long)||((Long)out.get(0))<0||((Long)out.get(0))>4)throw new IOException("Bad rule result");
            return ((Long)out.get(0)).intValue();
        }catch(RuntimeException ex){throw new IOException("Built-in nu_ rules unavailable",ex);}
    }
}
