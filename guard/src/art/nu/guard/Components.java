// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import android.os.SystemClock;
import java.io.*;
import java.util.*;
import java.util.zip.*;

/** A bounded, streaming second pass over selected members of eligible, installed APKs.
 * A match is a finding. A non-match never changes the incomplete package into a clean one.
 * Member names are used only for selection. Nothing is extracted to a filesystem. */
final class Components {
    static final long M=1024L*1024L,MAX_APK=2048L*M,PER_MEMBER=40*M,MAX_TOTAL=96*M;
    static final int MAX_ENTRIES=16000,MAX_STREAMS=48;
    long checked,attempted;
    String match="";
    static int priority(String raw){
        if(raw.length()==0||raw.length()>1024||raw.indexOf('\0')>=0)return -1;
        String s=raw.toLowerCase(Locale.ROOT);
        if(s.equals("classes.dex"))return 0;
        if(s.endsWith(".dex"))return 1;
        if(s.equals("androidmanifest.xml"))return 2;
        if(s.endsWith(".so"))return 3;
        if(s.endsWith(".jar")||s.endsWith(".apk")||s.endsWith(".wasm")||
                s.endsWith(".js")||s.endsWith(".sh"))return 4;
        return -1;
    }
    static boolean eligible(ZipEntry e){
        long size=e.getSize(),stored=e.getCompressedSize();
        return !e.isDirectory()&&size>0&&size<=PER_MEMBER&&stored>0&&stored<=PER_MEMBER+M&&
               size<=stored*150&&priority(e.getName())>=0;
    }
    void inspect(File apk,Session session,Engine engine,long deadline)throws InterruptedException{
        if(apk.length()<=0||apk.length()>MAX_APK||SystemClock.elapsedRealtime()>=deadline)return;
        long bytes=0;
        try(ZipFile zip=new ZipFile(apk)){
            if(zip.size()>MAX_ENTRIES)return;
            List<ZipEntry> items=new ArrayList<>();
            Enumeration<? extends ZipEntry> it=zip.entries();
            while(it.hasMoreElements()){
                engine.check();
                ZipEntry entry=it.nextElement();
                if(eligible(entry))items.add(entry);
            }
            items.sort(Comparator.comparingInt((ZipEntry e)->priority(e.getName())).thenComparingLong(ZipEntry::getSize));
            for(ZipEntry entry:items){
                engine.check();
                if(attempted>=MAX_STREAMS||SystemClock.elapsedRealtime()>=deadline)break;
                if(bytes+entry.getSize()>MAX_TOTAL)continue;
                bytes+=entry.getSize();attempted++;
                try(InputStream input=zip.getInputStream(entry)){
                    String result=session.component(input,entry.getSize(),entry.getCrc(),deadline);
                    if("incomplete".equals(result))continue;
                    checked++;
                    if(!"ok".equals(result)){match=result;return;}
                }catch(IOException unavailable){engine.check();if(engine.process==null||!engine.process.isAlive())return;}
            }
        }catch(IOException|SecurityException|IllegalArgumentException unsupported){engine.check();}
    }
}
