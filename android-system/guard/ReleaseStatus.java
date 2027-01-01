// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import android.content.Context;
import android.content.pm.PackageManager;
import android.os.Build;
import art.nu.policy.Rules;
import java.io.*;
import java.net.*;
import javax.net.ssl.HttpsURLConnection;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.regex.*;
import org.json.JSONObject;

/** Read-only public release comparison. Does not install code, change
 * permissions or affect the signed antivirus update workflow. */
final class ReleaseStatus {
    static final String ASB="https://source.android.com/docs/security/bulletin/asb-overview";
    static final String MOZ="https://product-details.mozilla.org/1.0/mobile_versions.json";
    static final String BASE_DATE="2026-12-05",BASE_FF="162.0.2";
    static final String SNAPSHOT="28 Dec 2026";
    static final int CAP_ASB=1024*1024,CAP_MOZ=32768;
    static final Pattern ENTRY=Pattern.compile("href=\"/docs/security/bulletin/(20[0-9]{2})/(20[0-9]{2}-[0-9]{2})-01\"");
    static final Pattern LEVEL=Pattern.compile("<td>\\s*(20[0-9]{2}-[0-9]{2})-01\\s*<br\\s*/?>\\s*(20[0-9]{2}-[0-9]{2})-05\\s*</td>");
    static final Pattern VERSION=Pattern.compile("[1-9][0-9]{0,3}(?:\\.[0-9]{1,5}){1,3}");
    final String patch,browser;
    final long finished;
    ReleaseStatus(String p,String b,long n){patch=p;browser=b;finished=n;}
    static ReleaseStatus baseline(){return new ReleaseStatus(null,null,0);}
    static void need(boolean yes)throws IOException{
        if(!yes)throw new IOException("Unrecognized release information.");
    }
    static String read(InputStream input,int limit)throws IOException{
        byte[] part=new byte[8192];
        ByteArrayOutputStream data=new ByteArrayOutputStream();
        for(int n;(n=input.read(part))!=-1;){
            need(n>0&&n<=limit-data.size());
            data.write(part,0,n);
        }
        need(data.size()>0);
        return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(data.toByteArray())).toString();
    }
    private static String readPublic(boolean android)throws IOException{
        String path=android?ASB:MOZ;
        int cap=android?CAP_ASB:CAP_MOZ;
        URL url=new URL(path);
        HttpsURLConnection c=(HttpsURLConnection)url.openConnection();
        c.setConnectTimeout(12000);
        c.setReadTimeout(14000);
        c.setInstanceFollowRedirects(false);
        c.setUseCaches(false);
        c.setRequestProperty("Accept-Language","en-US");
        c.setRequestProperty("User-Agent","nu-Guard/0.3.10");
        try{
            need(c.getResponseCode()==200&&path.equals(c.getURL().toString())&&c.getContentLengthLong()<=cap);
            try(InputStream f=c.getInputStream()){return read(f,cap);}
        }finally{c.disconnect();}
    }
    static String date(String text)throws IOException{
        need(text!=null&&text.matches("20[0-9]{2}-[0-9]{2}-[0-9]{2}"));
        try{
            LocalDate d=LocalDate.parse(text);
            need(d.getDayOfMonth()==1||d.getDayOfMonth()==5);
            return d.toString();
        }catch(java.time.DateTimeException bad){throw new IOException("Invalid patch date.");}
    }
    static String bulletin(String doc,LocalDate today)throws IOException{
        need(doc.length()<=CAP_ASB);
        String newest="",listed="";
        int hits=0;
        for(String row:doc.split("</tr>")){
            Matcher ref=ENTRY.matcher(row);
            if(!ref.find())continue;
            String month=ref.group(2);
            if(month.compareTo("2026-01")<0)continue;
            need(month.startsWith(ref.group(1)+"-")&&!ref.find());
            if(listed.compareTo(month)<0)listed=month;
            Matcher match=LEVEL.matcher(row);
            if(!match.find()||!month.equals(match.group(1))||!month.equals(match.group(2))||match.find())continue;
            String day=date(month+"-05");
            if(day.compareTo(newest)>0)newest=day;
            ++hits;
        }
        need(hits>=2&&newest.compareTo(BASE_DATE)>=0&&newest.equals(listed+"-05"));
        need(!LocalDate.parse(newest).isAfter(today.plusDays(10)));
        return newest;
    }
    static int[] parts(String version)throws IOException{
        need(version!=null&&version.length()<30&&VERSION.matcher(version).matches());
        int[] values=new int[4];
        int i=0;
        for(String part:version.split("\\."))values[i++]=Integer.parseInt(part);
        return values;
    }
    static int compare(String a,String b)throws IOException{
        int[] aa=parts(a),bb=parts(b);
        for(int i=0;i<aa.length;++i){
            if(aa[i]!=bb[i])return Integer.compare(aa[i],bb[i]);
        }
        return 0;
    }
    static String mozilla(String doc)throws Exception{
        need(doc.length()<=CAP_MOZ&&doc.indexOf('\\')<0);
        Matcher exact=Pattern.compile("\"version\"\\s*:\\s*\"([0-9.]+)\"").matcher(doc);
        need(exact.find());
        String value=exact.group(1);
        need(!exact.find()&&doc.indexOf("\"version\"")==doc.lastIndexOf("\"version\"")&&compare(value,BASE_FF)>=0);
        org.json.JSONTokener tok=new org.json.JSONTokener(doc);
        Object result=tok.nextValue();
        need(result instanceof JSONObject&&value.equals(((JSONObject)result).get("version"))&&tok.nextClean()==0);
        return value;
    }
    static ReleaseStatus load(){
        String asb=null,stable=null;
        try{asb=bulletin(readPublic(true),LocalDate.now(ZoneOffset.UTC));}catch(Exception unavailable){}
        if(!Thread.currentThread().isInterrupted()){
            try{stable=mozilla(readPublic(false));}catch(Exception unavailable){}
        }
        return new ReleaseStatus(asb,stable,System.currentTimeMillis());
    }
    static String installedFirefox(Context app){
        try{String v=app.getPackageManager().getPackageInfo("org.mozilla.firefox",0).versionName;
            parts(v);return v;
        }catch(PackageManager.NameNotFoundException|IOException|SecurityException absent){return null;}
    }
    static int evaluate(Context context,boolean patch,String installed,String ref,boolean live)throws IOException{
        int result=0;
        boolean known=false;
        try{
            result=patch?date(installed).compareTo(date(ref)):compare(installed,ref);
            known=true;
        }catch(IOException missing){}
        return Rules.evaluate(context,"Release","known",known,"behind",result<0,"live",live,"same",result==0);
    }
    static String status(Context context,boolean os,String installed,String reference,boolean live){
        try{
            switch(evaluate(context,os,installed,reference,live)){
                case 1:return os?"Behind the bulletin":"A newer release is listed";
                case 2:return os?"Matches the bulletin date":"Matches the stable release";
                case 3:return "Above this reference";
                case 4:return "Check online for a comparison";
                default:break;
            }
        }catch(IOException failed){}
        return "Unable to compare";
    }
    static String devicePatch(){
        try{return date(Build.VERSION.SECURITY_PATCH);}catch(IOException missing){return null;}
    }
}
