// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import android.net.LocalSocket;
import android.net.LocalSocketAddress;
import android.os.SystemClock;
import java.io.*;
import java.util.*;
import java.util.concurrent.TimeUnit;
import java.nio.charset.StandardCharsets;
import static art.nu.guard.Engine.need;

/** A single short-lived ClamAV process for a batch. Listens only in the private data directory. */
final class Session implements AutoCloseable {
    private final Engine engine;
    private final long fileLimit;
    private final int timeLimit;
    String lastGap="read";
    String lastLimit="";
    static String limit(String reply){
        if(!reply.endsWith(" FOUND"))return "";
        for(String tag:new String[]{"MaxScanSize","MaxFileSize","MaxRecursion","MaxFiles","MaxScanTime"}){
            if(reply.endsWith(": Heuristics.Limits.Exceeded."+tag+" FOUND"))return tag;
        }
        return "";
    }
    static String gap(String result,long elapsed,long limit){
        if(elapsed>=limit||result.contains("MaxScanTime"))return "time";
        if(result.contains("Heuristics.Encrypted."))return "encrypted";
        if(result.contains("Heuristics.Limits."))return "contents";
        return "read";
    }
    private Process task;
    private final File endpoint;
    private final ByteArrayOutputStream log=new ByteArrayOutputStream();
    static File configuration(Engine e,ScanMode mode,File endpoint)throws IOException{
        long fileLimit=mode.fileBytes;
        int timeLimit=mode.timeoutMs;
        File conf=new File(e.base,"clamd.conf");
        String text="LocalSocket "+endpoint+"\nLocalSocketMode 600\nFixStaleSocket yes\nForeground yes\n"+
            "DatabaseDirectory "+e.db+"\nCVDCertsDirectory "+e.certs+"\nTemporaryDirectory "+e.temp+"\n"+
            "OfficialDatabaseOnly yes\nBytecodeSecurity TrustSigned\nBytecodeUnsigned no\n"+
            "SelfCheck 0\nMaxThreads 2\nMaxQueue 8\nMaxScanTime "+timeLimit+"\nMaxFileSize "+(fileLimit/Components.M)+"M\n"+
            "MaxScanSize "+mode.expandedMiB+"M\nStreamMaxLength 256M\nMaxFiles "+mode.entryLimit+"\nMaxRecursion 17\n"+
            "AlertExceedsMax yes\nAlertEncrypted yes\nLogClean no\nFollowFileSymlinks no\nFollowDirectorySymlinks no\n";
        try(OutputStream out=new FileOutputStream(conf)){out.write(text.getBytes(StandardCharsets.UTF_8));}
        return conf;
    }
    Session(Engine e)throws Exception{this(e,ScanMode.STANDARD);}
    Session(Engine e,ScanMode mode)throws Exception{
        engine=e;fileLimit=mode.fileBytes;
        timeLimit=mode.timeoutMs;
        endpoint=new File(e.base,"local.sock");
        if(endpoint.exists())need(endpoint.delete(),"Remove stale scanner socket");
        File conf=configuration(e,mode,endpoint);
        try{
            task=e.executable("clamd",Arrays.asList("--config-file="+conf)).start();e.process=task;
            task.getOutputStream().close();
            Thread messages=new Thread(()->{
                try(InputStream s=task.getInputStream()){
                    byte[] b=new byte[512];int n;while((n=s.read(b))!=-1)if(log.size()<4096)log.write(b,0,n);
                }catch(IOException ignored){}
            },"nu-guard-service");
            messages.start();
            long deadline=SystemClock.elapsedRealtime()+145000;
            do {
                e.check();
                if(!task.isAlive()){messages.join(500);break;}
                if(endpoint.exists()){
                    try{if(request("PING",null,3000).equals("PONG"))return;}catch(IOException busy){}
                }
                Thread.sleep(150);
            }while(SystemClock.elapsedRealtime()<deadline);
            e.last=log.toString("UTF-8");
            throw new IOException("Scanner did not become ready.");
        }catch(Exception x){close();throw x;}
    }
    private String request(String command,byte[] control,int timeout)throws IOException{
        if(!task.isAlive())throw new IOException("The local scanner stopped.");
        try(LocalSocket socket=new LocalSocket()){
            socket.connect(new LocalSocketAddress(endpoint.getAbsolutePath(),LocalSocketAddress.Namespace.FILESYSTEM));
            socket.setSoTimeout(timeout);
            DataOutputStream writer=new DataOutputStream(socket.getOutputStream());
            writer.write(("z"+command+"\0").getBytes(StandardCharsets.UTF_8));
            if(control!=null){
                writer.writeInt(control.length);writer.write(control);writer.writeInt(0);
            }
            writer.flush();
            return response(socket.getInputStream());
        }
    }
    private static String response(InputStream in)throws IOException{
            ByteArrayOutputStream answer=new ByteArrayOutputStream();
            for(int i=0;i<8192;i++){
                int c=in.read();
                if(c==0)return answer.toString("UTF-8").trim();
                if(c<0)break;
                answer.write(c);
            }
            throw new EOFException("Incomplete response from local scanner.");
    }
    String component(InputStream input,long size,long crc,long deadline)throws IOException,InterruptedException{
        if(size<=0||size>Components.PER_MEMBER||crc<0||SystemClock.elapsedRealtime()>=deadline)return "incomplete";
        try(LocalSocket socket=new LocalSocket()){
            engine.check();
            socket.connect(new LocalSocketAddress(endpoint.getAbsolutePath(),LocalSocketAddress.Namespace.FILESYSTEM));
            socket.setSoTimeout((int)Math.min(115000,Math.max(1000,deadline-SystemClock.elapsedRealtime())));
            DataOutputStream writer=new DataOutputStream(socket.getOutputStream());
            writer.write("zINSTREAM\0".getBytes(StandardCharsets.US_ASCII));
            byte[] chunk=new byte[65536];
            java.util.zip.CRC32 sum=new java.util.zip.CRC32();
            long remaining=size;
            while(remaining>0){
                engine.check();
                if(SystemClock.elapsedRealtime()>=deadline)return "incomplete";
                int n=input.read(chunk,0,(int)Math.min(remaining,chunk.length));
                if(n<=0)return "incomplete";
                sum.update(chunk,0,n);writer.writeInt(n);writer.write(chunk,0,n);remaining-=n;
            }
            if(input.read()!=-1||sum.getValue()!=crc)return "incomplete";
            writer.writeInt(0);writer.flush();
            socket.setSoTimeout((int)Math.min(115000,Math.max(1000,deadline-SystemClock.elapsedRealtime())));
            return verdict(response(socket.getInputStream()));
        }
    }
    static String verdict(String response){
        if(response.endsWith(": OK"))return "ok";
        int k=response.lastIndexOf(": ");
        if(k<0||!response.endsWith(" FOUND"))return "incomplete";
        String rule=response.substring(k+2,response.length()-6);
        if(rule.contains("Heuristics.Limits.")||rule.contains("Heuristics.Encrypted."))return "incomplete";
        if(!rule.matches("[A-Za-z0-9._+/: -]{1,140}"))return "incomplete";
        return rule;
    }
    String test(byte[] sample)throws IOException{
        need(sample.length>0&&sample.length<=4096,"Control size");
        return verdict(request("INSTREAM",sample,120000));
    }
    String scan(File apk)throws Exception{
        engine.check();
        lastGap="read";lastLimit="";String path=apk.getCanonicalPath();
        // Only PackageManager-provided public APK paths. No path is taken from an intent or user text.
        if(!apk.isFile()||!apk.canRead()||apk.length()==0||apk.length()>fileLimit||
           !path.startsWith("/")||!path.endsWith(".apk")||path.indexOf('\n')>=0||path.indexOf('\r')>=0)return "incomplete";
        long begin=SystemClock.elapsedRealtime();
        String response;
        try{response=request("SCAN "+path,null,timeLimit+20000);}
        catch(IOException x){lastGap=gap("",SystemClock.elapsedRealtime()-begin,timeLimit);throw x;}
        long took=SystemClock.elapsedRealtime()-begin;
        lastGap=gap(response,took,timeLimit);lastLimit=limit(response);
        String result=verdict(response);
        // Keep any match. A delayed success cannot attest to full coverage.
        return result.equals("ok")&&took>=timeLimit?"incomplete":result;
    }
    @Override public void close(){
        if(task!=null){
            try{
                if(task.isAlive())task.destroy();
                if(!task.waitFor(3,TimeUnit.SECONDS))task.destroyForcibly();
            }catch(InterruptedException ex){task.destroyForcibly();Thread.currentThread().interrupt();}
        }
        engine.process=null;
        if(endpoint.exists())endpoint.delete();
    }
}
