// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;

import android.os.SystemClock;
import java.io.IOException;

/** Work budgets for public, installed APKs. No scheduled job may raise these limits. */
enum ScanMode {
    STANDARD(256,512,110,10000),
    EXTENDED(512,768,240,20000),
    // MaxScanSize counts the input plus data unpacked recursively. A typical 870 MiB
    // APK can use over 1900 MiB before secondary archive layers. Keep the 1 GiB
    // per-file, 30k entry and 3-hour batch limits independent of that budget.
    LARGE(1024,3072,1800,30000);

    final long fileBytes;
    final int expandedMiB, timeoutMs, entryLimit;
    ScanMode(int fileMiB,int expanded,int seconds,int entries){
        fileBytes=fileMiB*Components.M;
        expandedMiB=expanded;
        timeoutMs=seconds*1000;
        entryLimit=entries;
    }
    boolean manual(){return this!=STANDARD;}
    void allow(boolean background)throws IOException{
        Engine.need(!background||!manual(),"Higher scan limits are manual only");
    }
    static String largeResources(boolean starting,long memory,long disk,int temperature){
        if(temperature>=400)return "Let the battery cool down before continuing.";
        if(memory<(starting?3072:1536)*Components.M)return "Free more memory before reviewing large files.";
        if(disk<6144*Components.M)return "Free at least 6 GiB of space to review large files.";
        return "";
    }

    /** The scanner can be inside one archive for minutes. Check power and load
     * during that time. A stopped process must never contribute a clean verdict. */
    static final class Watch implements AutoCloseable {
        private final Thread worker;
        private volatile boolean closed;
        Watch(Engine engine,ScanMode mode,long started){
            if(!mode.manual()){worker=null;return;}
            worker=new Thread(()->{
                while(!closed&&!engine.cancelled){
                    try{Thread.sleep(10000);}catch(InterruptedException end){return;}
                    String reason;
                    try{
                        reason=SystemClock.elapsedRealtime()-started>=Engine.LONG_RUN_LIMIT?
                            "Three-hour window reached.":engine.readiness(false,mode);
                    }catch(RuntimeException error){reason="Cannot check device resources.";}
                    if(!reason.isEmpty()){
                        synchronized(this){
                            if(closed||engine.cancelled)return;
                            engine.pauseReason=reason;
                            engine.cancel();
                        }
                        return;
                    }
                }
            },"nu-guard-power-watch");
            worker.setDaemon(true);
            worker.start();
        }
        @Override public synchronized void close(){
            closed=true;
            if(worker!=null)worker.interrupt();
        }
    }
}
