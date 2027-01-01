// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import java.io.*;
import java.util.*;
import java.util.regex.*;
import java.text.*;
import java.nio.charset.StandardCharsets;
import java.security.*;

/**
 * Exact policies for the authenticated Termux main repository. This parser never
 * authenticates metadata itself. Use ONLY the clear text emitted by pinned gpgv.
 */
final class Catalog {
    static final String FINGERPRINT="CC72CF8BA7DBFA0182877D045A897D96E57CF20C";
    static final String TRUST="21c385d5a30107453bd60582d64e2f6e5f5ce11e340ac05e57f943f9c0235420";
    static final String BASE="1.5.5-1", BRANCH="1.5.";
    static final long EARLIEST=1797769512000L, DAY=86400000L;
    static final int M=1048576;
    static final String[] LIBS={"libclamav.so","libclammspack.so","libfreshclam.so"};
    static final String[] ARCH={"aarch64","x86_64"};
    static final String[] BASE_SHA={
        "7981a0bbedfb56ecf056cc10ac6c6e124295d5ddfb15bde93368ea5f5976e427",
        "4534ce091c3feaf58b10c108a1eddc8182c305b81de97f64caeed0c35951c78b"};
    static void need(boolean b,String why)throws IOException{if(!b)throw new IOException(why);}
    static String hex(byte[] b){
        final String digits="0123456789abcdef";StringBuilder out=new StringBuilder(2*b.length);
        for(byte v:b){out.append(digits.charAt((v&255)>>>4)).append(digits.charAt(v&15));}
        return out.toString();
    }
    static String sha(File f)throws Exception{
        MessageDigest dig=MessageDigest.getInstance("SHA-256");
        try(InputStream in=new FileInputStream(f)){
            byte[] buf=new byte[65536];int n;
            while((n=in.read(buf))!=-1)dig.update(buf,0,n);
        }
        return hex(dig.digest());
    }
    static int abi(String arch)throws IOException{
        for(int i=0;i<ARCH.length;i++)if(ARCH[i].equals(arch))return i;
        throw new IOException("Unsupported scanner architecture");
    }
    static String filename(String arch)throws IOException{abi(arch);return "main/binary-"+arch+"/Packages";}
    static final class Release {
        final long time;
        final String sha;
        final int size;
        Release(long t,String s,int n){time=t;sha=s;size=n;}
    }
    static void signature(int code,String log)throws IOException{
        int valid=0,good=0;
        for(String line:log.replace("\r","").split("\n")){
            if(!line.startsWith("[GNUPG:] "))continue;
            String[] fields=line.substring(9).split(" +");
            if(fields.length==0)continue;
            String op=fields[0];
            if(op.equals("VALIDSIG")){
                need(fields.length==11&&FINGERPRINT.equals(fields[1])&&FINGERPRINT.equals(fields[10])
                     &&Arrays.asList("8","9","10").contains(fields[8])&&fields[9].equals("01"),"Unexpected release signer or digest");
                valid++;
            }else if(op.equals("GOODSIG"))good++;
            else need(!Arrays.asList("EXPKEYSIG","EXPSIG","REVKEYSIG","BADSIG","ERRSIG","FAILURE","NO_PUBKEY",
                    "NODATA","BADARMOR","KEYEXPIRED","SIGEXPIRED","KEYREVOKED","ERROR").contains(op),"Invalid engine signature");
        }
        need(code==0&&valid==1&&good==1,"Cannot authenticate engine repository");
    }
    static String once(String body,String pattern)throws IOException{
        Matcher m=Pattern.compile("(?m)^"+pattern+"$").matcher(body);
        need(m.find(),"Missing signed release field");
        String v=m.group(1);need(!m.find(),"Duplicate release field");return v;
    }
    static Release release(String checked,String arch,long now,long last,boolean live)throws IOException{
        String m=checked.replace("\r\n","\n");
        need(m.length()>0&&m.length()<=262144&&m.indexOf('\r')<0&&m.indexOf('\0')<0,"Release format");
        need(once(m,"Origin: (.*)").equals("termux-main stable")&&once(m,"Suite: (.*)").equals("stable")&&
             once(m,"Codename: (.*)").equals("stable")&&once(m,"Components: (.*)").equals("main"),"Wrong update source");
        String t=once(m,"Date: (.*)");
        need(t.matches("[A-Za-z]{3}, [ 0-9]?[0-9] [A-Za-z]{3} [0-9]{4} [0-9:]{8} UTC"),"Bad date");
        SimpleDateFormat fmt=new SimpleDateFormat("EEE, d MMM yyyy HH:mm:ss 'UTC'",Locale.US);
        fmt.setTimeZone(TimeZone.getTimeZone("UTC"));fmt.setLenient(false);
        ParsePosition pos=new ParsePosition(0);
        Date parsed=fmt.parse(t.replace(",  ",", "),pos);
        need(parsed!=null&&pos.getIndex()==t.replace(",  ",", ").length(),"Cannot confirm release date");
        long time=parsed.getTime();
        need(time>=EARLIEST&&time>=last,"Older engine index rejected");
        if(live)need(time<=now+600000&&time>=now-3*DAY,"Check the device clock or wait for fresh metadata");
        once(m,"(SHA256:)");
        String file=filename(arch);
        String entry=once(m," ([a-f0-9]{64} +[1-9][0-9]{0,7}) "+Pattern.quote(file));
        String[] parts=entry.split(" +");
        int size=Integer.parseInt(parts[1]);
        need(size>0&&size<=8*M,"Bad engine index size");
        return new Release(time,parts[0],size);
    }
    static long rank(String s)throws IOException{
        Matcher m=Pattern.compile("1\\.5\\.(0|[1-9][0-9]{0,4})(?:-([1-9][0-9]{0,4}))?").matcher(s);
        need(m.matches(),"A new engine series needs a compatible Guard app");
        return Long.parseLong(m.group(1))*100000L+(m.group(2)==null?0:Integer.parseInt(m.group(2)));
    }
    static final class Entry {
        final String version,file,sha,engine,arch;
        final int size;
        Entry(Map<String,String> p,String a)throws IOException{
            abi(a);arch=a;
            need(p.keySet().containsAll(Arrays.asList("Version","Filename","SHA256","Size","Architecture","Package"))&&
                    "clamav".equals(p.get("Package"))&&a.equals(p.get("Architecture")),"Wrong engine package");
            version=p.get("Version");file=p.get("Filename");sha=p.get("SHA256");
            rank(version);
            engine=version.split("-")[0];
            need(file.equals("pool/main/c/clamav/clamav_"+version+"_"+arch+".deb"),"Unexpected engine path");
            need(sha.matches("[a-f0-9]{64}")&&p.get("Size").matches("[1-9][0-9]{0,7}"),"Invalid engine digest or size");
            size=Integer.parseInt(p.get("Size"));
            need(size<=24*M&&size>=M,"Unsupported engine download size");
            if(version.equals(BASE))need(sha.equals(BASE_SHA[abi(a)]),"The supplied engine was republished unexpectedly");
        }
        void allowed(String floor,String digest)throws IOException{
            long next=rank(version), current=rank(floor);
            need(next>=rank(BASE)&&next>=current,"Engine rollback rejected");
            if(next==current)need(sha.equals(digest),"Unexpected change to the installed version");
        }
    }
    static Entry packages(File index,Release sign,String arch)throws Exception{
        need(index.length()==sign.size&&sha(index).equals(sign.sha),"Index differs from signed release");
        Entry chosen=null;
        try(BufferedReader r=new BufferedReader(new InputStreamReader(new FileInputStream(index),StandardCharsets.UTF_8))){
            Map<String,String> p=new HashMap<>();
            boolean dup=false;
            for(;;){
                String s=r.readLine();
                if(s==null||s.isEmpty()){
                    if("clamav".equals(p.get("Package"))){
                        need(!dup&&chosen==null,"Ambiguous engine record");
                        chosen=new Entry(p,arch);
                    }
                    if(s==null)break;
                    p.clear();dup=false;continue;
                }
                need(s.length()<65536&&p.size()<200&&s.indexOf('\0')<0,"Bad package record");
                int k=s.indexOf(": ");
                if(s.startsWith(" ")||k<1)continue;
                String name=s.substring(0,k);
                if(p.put(name,s.substring(k+2))!=null){
                    need(!name.equals("Package"),"Repeated package name");
                    dup=true;
                }
            }
        }
        need(chosen!=null,"No signed engine for this device");return chosen;
    }
}
