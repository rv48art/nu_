// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.Context;
import android.content.res.AssetManager;
import android.media.*;
import android.os.*;
import android.speech.*;
import java.util.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.concurrent.*;
import java.util.zip.*;
import org.json.*;

/** Offline English speech. The model and the decoder ship in the signed APK.
 * This class writes model files only. Audio samples and transcripts stay in memory. */
final class LocalEar {
    private static final String VERSION="vosk-model-small-en-us-0.15";
    private static final int RATE=16000;
    static final ExecutorService CPU=Executors.newSingleThreadExecutor();
    private static final Handler MAIN=new Handler(Looper.getMainLooper());
    private static long model;
    private static boolean linked,verified;
    private static int epoch;
    private static native long load0(String directory);
    private static native void drop0(long handle);
    private static native long open0(long handle);
    private static native int push0(long decoder,short[] data,int count);
    private static native String text0(long decoder,int mode);
    private static native void close0(long decoder);
    private static String hex(byte[] data){
        StringBuilder s=new StringBuilder();for(byte b:data)s.append(String.format(Locale.ROOT,"%02x",b&255));return s.toString();
    }
    static final class Entry {
        final String hash,name;
        final long size;
        final File file;
        Entry(File root,String line)throws IOException{
            String[] fields=line.split(" ",3);
            hash=fields[0];size=Long.parseLong(fields[1]);name=fields[2];
            file=new File(root,name);
            if(!name.matches("[a-zA-Z0-9._/-]{1,140}")||name.contains("..")||name.startsWith("/")||
                size<=0||size>64L*1024*1024||!file.getCanonicalPath().startsWith(root.getCanonicalPath()+File.separator))
                throw new IOException("Invalid speech data");
        }
        boolean check(InputStream input,FileOutputStream copy)throws Exception{
            MessageDigest digest=MessageDigest.getInstance("SHA-256");byte[] b=new byte[65536];long n=0;
            for(int len;(len=input.read(b))!=-1;){
                if((n+=len)>size)throw new IOException();
                digest.update(b,0,len);if(copy!=null)copy.write(b,0,len);
            }
            return n==size&&hash.equals(hex(digest.digest()));
        }
        boolean available()throws Exception{
            if(!file.isFile()||file.length()!=size)return false;
            try(FileInputStream in=new FileInputStream(file)){return check(in,null);}
        }
    }
    private static File install(Context app)throws Exception{
        File root=new File(app.getNoBackupFilesDir(),VERSION);
        if(verified&&root.isDirectory())return root;
        String rows=Home.read(app.getAssets().open("speech-files.txt"),12000);
        Map<String,Entry> expected=new HashMap<>();
        boolean available=true;
        for(String row:rows.trim().split("\\n")){
            Entry e=new Entry(root,row);
            if(expected.put(e.name,e)!=null)throw new IOException();
            if(available&&!e.available())available=false;
        }
        if(expected.size()!=14)throw new IOException("Invalid speech model list");
        if(!available){
            try(ZipInputStream zip=new ZipInputStream(new BufferedInputStream(app.getAssets().open("speech.zip",AssetManager.ACCESS_STREAMING),65536))){
                for(ZipEntry z;(z=zip.getNextEntry())!=null;){
                    if(z.isDirectory())continue;
                    if(!z.getName().startsWith(VERSION+"/"))throw new IOException();
                    Entry e=expected.remove(z.getName().substring(VERSION.length()+1));
                    if(e==null)throw new IOException();
                    File dir=e.file.getParentFile();
                    if(dir==null||!dir.isDirectory()&&!dir.mkdirs())throw new IOException();
                    File temp=new File(dir,e.file.getName()+".part");
                    try{
                        try(FileOutputStream file=new FileOutputStream(temp)){
                            if(!e.check(zip,file))throw new IOException();
                            file.getFD().sync();
                        }
                        if(!temp.renameTo(e.file))throw new IOException();
                    }finally{if(temp.exists())temp.delete();}
                }
                if(!expected.isEmpty())throw new IOException();
            }
        }
        verified=true;return root;
    }
    static void warm(Context context){
        Context app=context.getApplicationContext();
        CPU.execute(()->{try{prepare(app);}catch(Exception|LinkageError|OutOfMemoryError ignored){}});
    }
    private static synchronized void prepare(Context app)throws Exception{
        if(!linked){System.loadLibrary("nu_ear");linked=true;}
        if(model==0)model=load0(install(app).getAbsolutePath());
        if(model==0)throw new IOException();
        int n=++epoch;
        MAIN.postDelayed(()->CPU.execute(()->expire(n)),180000);
    }
    private static synchronized void expire(int n){
        if(epoch==n&&model!=0){drop0(model);model=0;}
    }
    static void releaseMemory(){CPU.execute(()->{synchronized(LocalEar.class){expire(epoch);}});}
    static final class Stream implements Closeable {
        private long decoder;
        private final StringBuilder accepted=new StringBuilder();
        private int words;private double sum;
        private float lowest=1;
        Stream(Context context)throws Exception{
            synchronized(LocalEar.class){
                prepare(context.getApplicationContext());
                decoder=open0(model);
            }
            if(decoder==0)throw new IOException();
        }
        private void append(int mode)throws Exception{
            JSONObject data=new JSONObject(text0(decoder,mode));
            String s=data.optString("text","").trim();
            if(!s.isEmpty()){
                if(accepted.length()>0)accepted.append(' ');
                accepted.append(s);
            }
            JSONArray results=data.optJSONArray("result");
            if(results!=null)for(int i=0;i<results.length();i++){
                float confidence=(float)results.getJSONObject(i).optDouble("conf",0);
                if(!Float.isFinite(confidence))continue;
                sum+=confidence;words++;lowest=Math.min(lowest,confidence);
            }
        }
        boolean feed(short[] samples,int n)throws Exception{
            int result=push0(decoder,samples,n);
            if(result<0)throw new IOException();
            if(result>0)append(1);
            return result>0&&accepted.length()>0;
        }
        String partial()throws Exception{
            return (accepted.toString()+" "+new JSONObject(text0(decoder,0)).optString("partial","")).trim();
        }
        String finish()throws Exception{append(2);return accepted.toString();}
        float score(){return words==0?0:Math.min((float)(sum/words),lowest+.32f);}
        @Override public void close(){if(decoder!=0){close0(decoder);decoder=0;}}
    }
    final Context app;
    final RecognitionListener listener;
    final boolean hold;
    volatile boolean cancelled,done;
    final Object lock=new Object();
    AudioRecord mic;
    LocalEar(Context c,RecognitionListener callback,boolean held){app=c.getApplicationContext();listener=callback;hold=held;}
    // The recorder and the decoder run independently. A cold decoder must
    // never make the user repeat the first few words or block a touch event.
    // 165 x 100 ms of 16 kHz, 16-bit mono plus one end marker. Nothing on disk.
    private static final ExecutorService INPUT=Executors.newSingleThreadExecutor();
    private static final short[] END=new short[0];
    final BlockingQueue<short[]> packets=new ArrayBlockingQueue<>(170);
    volatile boolean invalid;
    void start(){
        CPU.execute(this::decode);
        INPUT.execute(this::capture);
    }
    void stop(){
        done=true;
        synchronized(lock){
            if(mic!=null)try{mic.stop();}catch(RuntimeException ignored){}
        }
    }
    void cancel(){cancelled=true;stop();discard();packets.offer(END);}
    void discard(){short[] b;while((b=packets.poll())!=null)Arrays.fill(b,(short)0);}
    void deliver(Runnable event){if(!cancelled)MAIN.post(()->{if(!cancelled)event.run();});}
    void fault(int error){
        invalid=true;
        deliver(()->listener.onError(error));
    }
    static Bundle result(String text,float confidence){
        Bundle b=new Bundle();
        b.putStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION,new ArrayList<>(Collections.singletonList(text)));
        b.putFloatArray(SpeechRecognizer.CONFIDENCE_SCORES,new float[]{confidence});
        return b;
    }
    void input(short[] frame,int n)throws IOException{
        if(done||cancelled||invalid)return;
        if(n<1||n>1600||frame.length<n)throw new IOException();
        double power=0;
        for(int i=0;i<n;++i){double sample=frame[i];power+=sample*sample;}
        float volume=(float)Math.min(11,Math.sqrt(power/n)/270)-2;
        deliver(()->listener.onRmsChanged(volume));
        short[] segment=Arrays.copyOf(frame,n);
        if(!packets.offer(segment)){Arrays.fill(segment,(short)0);throw new IOException("Recording backlog");}
        if(cancelled||invalid){discard();packets.offer(END);}
    }
    void end(){
        if(!packets.offer(END)){fault(SpeechRecognizer.ERROR_AUDIO);discard();packets.offer(END);}
        if(!invalid)deliver(listener::onEndOfSpeech);
    }
    void capture(){
        if(done||cancelled||invalid){end();return;}
        short[] frame=new short[1600]; // 100 ms of mono PCM
        try{
            int length=AudioRecord.getMinBufferSize(RATE,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT);
            if(length<0)throw new IOException();
            AudioRecord device=new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION,RATE,AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,Math.max(RATE*4,length*3));
            try{
                synchronized(lock){
                    if(done||cancelled||invalid)return;
                    mic=device;
                    if(mic.getState()!=AudioRecord.STATE_INITIALIZED)throw new IOException();
                    mic.startRecording();
                    if(mic.getRecordingState()!=AudioRecord.RECORDSTATE_RECORDING)throw new IOException();
                }
                deliver(()->listener.onReadyForSpeech(new Bundle()));
                long start=SystemClock.elapsedRealtime();
                for(int block=0;!cancelled&&!done&&!invalid&&block<165;block++){
                    if(SystemClock.elapsedRealtime()-start>16500)break;
                    int n=device.read(frame,0,frame.length,AudioRecord.READ_BLOCKING);
                    if(n<=0){if(done||cancelled)break;throw new IOException();}
                    input(frame,n);
                }
            }finally{
                synchronized(lock){
                    if(mic!=null){
                        try{mic.stop();}catch(RuntimeException ignored){}
                        mic=null;
                    }
                }
                device.release();
            }
        }catch(SecurityException denied){fault(SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS);}
        catch(Exception|LinkageError|OutOfMemoryError failed){fault(SpeechRecognizer.ERROR_AUDIO);}
        finally{Arrays.fill(frame,(short)0);end();}
    }
    void decode(){
        if(cancelled||invalid){discard();return;}
        try(Stream stream=new Stream(app)){
            int block=0;
            while(!cancelled&&!invalid){
                short[] frame=packets.poll(20,TimeUnit.SECONDS);
                if(frame==null)throw new IOException();
                if(frame==END)break;
                try{
                    boolean complete=stream.feed(frame,frame.length);
                    if(!hold&&complete){stop();break;}
                    if(++block%2==0){
                        String s=stream.partial();
                        if(!s.isEmpty())deliver(()->listener.onPartialResults(result(s,0)));
                    }
                }finally{Arrays.fill(frame,(short)0);}
            }
            if(cancelled||invalid)return;
            String transcript=stream.finish();float confidence=stream.score();
            deliver(()->listener.onResults(result(transcript,confidence)));
        }catch(Exception|LinkageError|OutOfMemoryError failed){fault(SpeechRecognizer.ERROR_AUDIO);}
        finally{stop();discard();}
    }
}
