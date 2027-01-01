// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.portal;

import android.content.Context;
import android.graphics.Bitmap;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.os.SystemClock;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.TimeZone;

/** Serializes native calls. Only fixed UI commands cross from the guest. Android chooses and launches phone apps. */
final class Machine {
    interface Display {
        void stage(String state);
        void shelf(String mode);
        void screen();
        void keyboard(boolean open);
        void closed(boolean safe,String explanation);
    }
    private static native boolean start(String firmware,String kernel,String rom,String home);
    private static native boolean alive();
    private static native void release();
    private static native boolean freeze(boolean pause);
    private static native boolean send(byte[] data);
    private static native int receive(byte[] into);
    private static native boolean copyScreen(Bitmap into);

    final Bitmap bitmap=Bitmap.createBitmap(512,1024,Bitmap.Config.ARGB_8888);
    private final Context app;
    private final HandlerThread cpu=new HandlerThread("nu-linux");
    private final Handler events=new Handler(Looper.getMainLooper());
    private final Handler worker;
    private final byte[] console=new byte[8192];
    private final StringBuilder line=new StringBuilder(160);
    private final ArrayDeque<byte[]> queue=new ArrayDeque<>();
    private int queued;
    private final Runnable pump=this::poll;
    private boolean started,visible=true,dirty,closing,off,unmounted,up,failed,paused,stopped,init,overflow;
    private String problem="";
    private volatile Display display;
    private Disk disk;
    private long busyUntil;
    volatile String view="";
    volatile boolean ready,acceptsText;
    volatile int frames,jobStatus=-1,jobCount;

    Machine(Context context,Display listener){
        app=context.getApplicationContext();display=listener;
        cpu.start();worker=new Handler(cpu.getLooper());
    }
    private void state(String name){
        events.post(()->{Display d=display;if(d!=null)d.stage(name);});
    }
    private void keyboard(boolean show){
        acceptsText=show;
        events.post(()->{Display d=display;if(d!=null)d.keyboard(show);});
    }
    void boot(){
        worker.post(()->{
            if(started||stopped)return;
            state("Verifying Linux");
            try{
                System.loadLibrary("nuportal");
                disk=new Disk(app);
                disk.prepare();
                state("Starting the virtual CPU");
                started=start(disk.firmware.getAbsolutePath(),disk.kernel.getAbsolutePath(),disk.rom.getAbsolutePath(),disk.home.getAbsolutePath());
                if(!started){stop(false,"The virtual machine could not start. Close other apps and try again.");return;}
                busyUntil=SystemClock.uptimeMillis()+2000;
                schedule(0);
            }catch(Disk.Problem e){stop(false,e.getMessage());}
            catch(IOException|RuntimeException|LinkageError|OutOfMemoryError e){
                stop(false,"Could not start the Linux system. Check free space and reopen Portal.");
            }
        });
    }
    private void schedule(long ms){
        worker.removeCallbacks(pump);
        if(!stopped&&!paused)worker.postDelayed(pump,ms);
    }
    private void clock(){
        int offset=TimeZone.getDefault().getOffset(System.currentTimeMillis())/60000;
        enqueue("Z "+offset);
    }
    private void enqueue(String record){
        if(!started||stopped||closing||record.indexOf('\n')>=0||record.length()>1200)return;
        byte[] raw=(record+"\n").getBytes(StandardCharsets.US_ASCII);
        if(queued+raw.length>24576){
            state("Input full");return;
        }
        queue.addLast(raw);queued+=raw.length;
        busyUntil=SystemClock.uptimeMillis()+1100;
        schedule(0);
    }
    void post(String command){
        if(ready)worker.post(()->enqueue(command));
    }
    void pause(boolean pause){
        worker.post(()->{
            if(stopped)return;
            visible=!pause;
            if(started&&alive()&&!closing){
                if(pause){
                    if(!paused&&freeze(true)){paused=true;worker.removeCallbacks(pump);}
                }else{
                    if(paused&&!freeze(false)){stop(false,"Linux could not resume. Reopen Portal.");return;}
                    paused=false;if(up)clock();schedule(0);
                }
            }
        });
    }
    void detach(boolean finish){
        display=null;
        if(finish)worker.post(()->{
            if(stopped)return;
            visible=true;
            if(paused&&started){freeze(false);paused=false;}
            if(started){enqueue("Q");schedule(0);}
            else stop(false,"The app closed during startup.");
        });
    }
    private void stop(boolean normal,String reason){
        if(stopped)return;
        stopped=true;ready=false;acceptsText=false;
        worker.removeCallbacksAndMessages(null);
        if(started){release();started=false;}
        if(disk!=null){
            if(normal)try{disk.sync();}catch(IOException e){normal=false;reason="Could not confirm the final disk write. Your existing disk has been kept.";}
            disk.close();
        }
        boolean safe=normal;
        String note=reason;
        events.post(()->{Display d=display;if(d!=null)d.closed(safe,note);});
        cpu.quitSafely();
    }
    private void parse(String s){
        if(s.contains("Linux version ")&&!init)state("Booting Linux");
        if(s.equals("NU:INIT")){init=true;state("Starting Linux");}
        else if(s.equals("NU:READ-ONLY"))state("Mounting the home disk");
        else if(s.equals("NU:DISK-OPEN"))state("Opening your Linux session");
        else if(s.equals("NU:DISPLAY"))state("Starting nu_ Home");
        else if(s.startsWith("NU:ERROR ")){
            failed=true;
            problem=s.contains("Home disk")?"Linux could not mount your disk. The original data was kept.":"Linux could not finish starting. Your disk has been kept.";
        }
        else if(s.equals("NU:READY")){
            up=true;ready=true;clock();dirty=true;state("Ready");
        }else if(s.equals("NU:FRAME"))dirty=true;
        else if(s.equals("NU:IME 1")&&up)keyboard(true);
        else if(s.equals("NU:IME 0")&&up)keyboard(false);
        else if(s.matches("NU:VIEW [A-Z]{3,16}"))view=s.substring(8);
        else if(up&&s.matches("NU:SHELF (ALL|GAMES|AUKU|GUARD|OIDAR)")){
            // Only a fixed view name crosses over. Launches require a separate Android tap.
            String mode=s.substring(9);
            events.post(()->{Display d=display;if(d!=null)d.shelf(mode);});
        }
        else if(s.startsWith("NU:JOB-DONE ")){
            jobStatus=s.endsWith(" 0")?0:1;jobCount++;
        }else if(s.equals("NU:CLOSING")){
            closing=true;ready=false;up=false;keyboard(false);state("Closing Linux");
        }else if(s.equals("NU:DISK-CLOSED"))unmounted=true;
        else if(s.equals("NU:SAFE-OFF"))off=true;
        else if(s.equals("NU:HOME-RESTART")){
            keyboard(false);up=false;ready=false;state("Reopening Linux Home");
        }else if(s.equals("NU:STOP-ERROR"))failed=true;
    }
    private void drain(){
        for(int batch=0;batch<8;batch++){
            int n=receive(console);if(n==0)break;
            for(int i=0;i<n;i++){
                int c=console[i]&255;
                if(c=='\n'){
                    if(!overflow)parse(line.toString());
                    line.setLength(0);overflow=false;
                }else if(c>=32&&c<=126){
                    if(line.length()<260)line.append((char)c);else overflow=true;
                }
            }
        }
    }
    private void poll(){
        if(stopped||!started||paused)return;
        drain();
        if(!alive()){
            drain();
            stop(off&&unmounted&&closing&&!failed,problem.isEmpty()?"Linux stopped unexpectedly. Your disk has been kept.":problem);
            return;
        }
        if(!visible&&!closing&&freeze(true)){paused=true;return;}
        if(!queue.isEmpty()&&send(queue.peekFirst()))queued-=queue.removeFirst().length;
        if(dirty&&(up||closing)){
            synchronized(bitmap){dirty=!copyScreen(bitmap);}
            if(!dirty){
                frames++;
                events.post(()->{Display d=display;if(d!=null)d.screen();});
            }
        }
        schedule(!queue.isEmpty()?7:!up?60:SystemClock.uptimeMillis()<busyUntil?18:220);
    }
}
