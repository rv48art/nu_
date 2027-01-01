// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import art.nu.policy.Rules;
import java.io.*;
import java.util.*;
import java.util.function.Consumer;
import java.security.*;
import org.json.*;
import java.nio.charset.StandardCharsets;

/** Compares the read-only, factory-supplied APKs with the catalogue in the
 * same product partition. An independent signing authority or malware
 * verdict cannot be established by this check. */
final class ProductIntegrity {
    static final File INDEX=new File("/product/etc/nu-product.json");
    static final class Result {
        int ok,missing,changed;
        long bytes;
        final ArrayList<String> attention=new ArrayList<>();
        int count(){return ok+missing+changed;}
        String summary(){
            String detail=attention.isEmpty()?"":"\nReview "+String.join(", ",attention);
            return ok+" of "+count()+" original APK files match the OS catalogue. "+changed+
                " different. "+missing+" unreadable."+detail+"\nChecks the original files only. Review installed updates in an app scan.";
        }
    }
    static int evaluate(Engine e,boolean readable,boolean exact,boolean full,boolean match)throws IOException{
        return Rules.evaluate(e.app,"FileIntegrity","readable",readable,"exact_size",exact,
                            "full_read",full,"exact_hash",match);
    }
    static String factoryName(Engine e,String base,int index,boolean appSet)throws IOException{
        if(base==null||!base.matches("Nu_[a-zA-Z0-9_]+")||index<0||index>32)
            throw new IOException("Invalid factory app name.");
        int rule=Rules.evaluate(e.app,"FactoryName","split",index>0,"app_set",appSet);
        if(index==0&&rule==0)return base+".apk";
        if(index>0&&rule==(appSet?2:1))
            return (rule==2?base+"-":"")+"config.harures"+index+".apk";
        throw new IOException("Unexpected file layout.");
    }
    static Result check(Engine e, Consumer<String> progress)throws Exception{
        if(!INDEX.isFile()||INDEX.length()<80||INDEX.length()>1024*1024)
            throw new IllegalStateException("Product catalogue unavailable");
        byte[] index=new byte[(int)INDEX.length()];
        try(DataInputStream in=new DataInputStream(new FileInputStream(INDEX))){
            in.readFully(index);
            if(in.read()!=-1)throw new IOException("Check the OS catalogue.");
        }
        JSONObject catalog=new JSONObject(new String(index,StandardCharsets.UTF_8));
        boolean appSet="NU17BOARD53".equals(catalog.optString("version",""));
        JSONArray pkgs=catalog.getJSONArray("packages");
        if(pkgs.length()<1||pkgs.length()>256)throw new IOException("Check the OS catalogue.");
        Result result=new Result();
        byte[] buf=new byte[512*1024];
        Set<String> used=new HashSet<>();
        for(int i=0;i<pkgs.length();i++){
            JSONObject row=pkgs.getJSONObject(i);
            String id=row.getString("id"),base=row.getString("directory");
            if(!id.matches("[A-Za-z0-9_]+(\\.[A-Za-z0-9_]+)+")||!base.equals("Nu_"+id.replace('.','_')))
                throw new IOException("Invalid OS file identity.");
            JSONArray parts=row.optJSONArray("splits");
            int count=1+(parts==null?0:parts.length());
            if(count>33)throw new IOException("Invalid OS split count.");
            for(int j=0;j<count;j++){
                e.check();
                JSONObject part=j==0?row:parts.getJSONObject(j-1);
                String fileName=factoryName(e,base,j,appSet);
                String expected=part.getString("sha256");
                long size=part.getLong("bytes");
                if(!id.equals(part.getString("id"))||((appSet||j!=0)&&!fileName.equals(part.getString("apk")))||
                   !expected.matches("[0-9a-f]{64}")||size<=0||size>2147483648L)
                    throw new IOException("Invalid OS file record.");
                File f=new File("/product/app/"+base+"/"+fileName);
                if(!used.add(f.getPath()))throw new IOException("Duplicate OS file record.");
                boolean readable=false,exact=false,complete=false,match=false;
                progress.accept("Reading original app "+(i+1)+" of "+pkgs.length()+(count>1?" · file "+(j+1)+" of "+count:""));
                try{
                    readable=f.isFile()&&f.canRead()&&f.getCanonicalFile().equals(f);
                    exact=readable&&f.length()==size;
                    if(exact){
                        MessageDigest digest=MessageDigest.getInstance("SHA-256");
                        try(InputStream in=new FileInputStream(f)){
                            long left=size;
                            int n;
                            while(left>0&&(n=in.read(buf,0,(int)Math.min(left,buf.length)))>0){
                                e.check();
                                digest.update(buf,0,n);left-=n;result.bytes+=n;
                            }
                            complete=left==0&&in.read()==-1;
                        }
                        StringBuilder computed=new StringBuilder();
                        for(byte b:digest.digest()){
                            computed.append(Character.forDigit((b&255)>>>4,16));
                            computed.append(Character.forDigit(b&15,16));
                        }
                        match=expected.contentEquals(computed);
                    }
                }catch(IOException|SecurityException ex){complete=false;readable=false;}
                int verdict=evaluate(e,readable,exact,complete,match);
                if(verdict==1)result.ok++;
                else{
                    if(verdict==2)result.changed++;else result.missing++;
                    if(result.attention.size()<3)result.attention.add(id+(j==0?"":" · split "+j));
                }
            }
        }
        e.check();
        return result;
    }
}
