// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.view.accessibility.*;
import java.util.*;
import java.util.function.BooleanSupplier;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.io.*;

/** Instrumentation for the emulator. Never bundled in the user APK. */
public final class AppChecks extends Instrumentation {
    Phone app;
    Edition v;
    String suite;
    File root;
    int count;
    boolean film;
    long pressedAt;
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        suite=b.getString("suite","core");
        film="film".equals(suite);
        start();
    }
    void say(String text){
        Bundle b=new Bundle();b.putString("stream",text+"\n");sendStatus(1,b);
    }
    void check(boolean ok,String text){if(!ok)throw new AssertionError(text);count++;}
    void ui(Runnable action){
        AtomicReference<Throwable> problem=new AtomicReference<>();
        runOnMainSync(()->{try{action.run();}catch(Throwable e){problem.set(e);}});
        if(problem.get()!=null)throw new AssertionError(problem.get());
    }
    boolean is(BooleanSupplier test){
        AtomicBoolean answer=new AtomicBoolean();
        ui(()->answer.set(test.getAsBoolean()));return answer.get();
    }
    void until(BooleanSupplier test,String text){
        long start=SystemClock.uptimeMillis();
        do{
            if(is(()->!app.failed&&test.getAsBoolean())){count++;return;}
            if(app.failed)throw new AssertionError("App error · "+text);
            SystemClock.sleep(44);
        }while(SystemClock.uptimeMillis()-start<18000);
        throw new AssertionError("Timeout · "+text);
    }
    void pause(int ms){SystemClock.sleep(ms);}
    void look(int ms){if(film)pause(ms);}
    void page(int id){
        until(()->v.lastView==id&&app.vm.i(0)==id,"View "+id);
        ui(()->{
            Set<Integer> ids=new HashSet<>();
            for(int i=0;i<v.zoneCount;i++){
                Stage.Hit hit=v.zones.get(i);
                check(ids.add(hit.id),"Duplicate control "+hit.id);
                check(!hit.rect.isEmpty()&&!hit.name.isEmpty(),"Empty control "+hit.id);
            }
        });
    }
    void pointer(int event,float x,float y){
        long now=SystemClock.uptimeMillis();
        if(event==MotionEvent.ACTION_DOWN)pressedAt=now;
        MotionEvent e=MotionEvent.obtain(pressedAt,now,event,v.ox+x*v.scale,v.oy+y*v.scale,0);
        try{check(v.dispatchTouchEvent(e),"Touch delivery");}finally{e.recycle();}
    }
    void touch(float x,float y){ui(()->{pointer(0,x,y);pointer(1,x,y);});}
    void tap(int id){
        until(()->v.find(id)!=null,"Button "+id);
        ui(()->{
            Stage.Hit zone=v.find(id);
            float x=zone.rect.centerX(),y=zone.rect.centerY();
            check(v.adjust(v.locate((int)x,(int)y),(int)x,(int)y)==id,"Covered target "+id);
            pointer(0,x,y);pointer(1,x,y);
        });
        look(170);
    }
    void access(int id){
        until(()->v.find(id)!=null,"Accessible control "+id);
        ui(()->{
            AccessibilityNodeProvider api=v.getAccessibilityNodeProvider();
            AccessibilityNodeInfo n=api.createAccessibilityNodeInfo(id);
            check(n!=null&&n.isEnabled()&&n.isClickable()&&n.getContentDescription()!=null,"Named control");
            check(api.performAction(id,AccessibilityNodeInfo.ACTION_CLICK,null),"Accessibility click");
        });
    }
    void photo(String name)throws Exception{photo(name,null);}
    void photo(String name,Runnable afterCopy)throws Exception{
        if(film){if(afterCopy!=null)afterCopy.run();else look(1180);return;}
        int[] before={0};
        ui(()->{before[0]=(int)v.frames;v.invalidate();});
        until(()->v.frames>before[0],"Rendered "+name);
        pause(230);
        CountDownLatch copy=new CountDownLatch(1);
        AtomicInteger result=new AtomicInteger(-1);
        Bitmap frame=Bitmap.createBitmap(v.getWidth(),v.getHeight(),Bitmap.Config.ARGB_8888);
        try{
            ui(()->PixelCopy.request(app.getWindow(),frame,s->{result.set(s);copy.countDown();},new Handler(Looper.getMainLooper())));
            check(copy.await(10,TimeUnit.SECONDS)&&result.get()==PixelCopy.SUCCESS,"Actual rendered frame "+name);
            if(afterCopy!=null)afterCopy.run();
            Set<Integer> colors=new HashSet<>();
            for(int i=12;i<frame.getWidth();i+=9)for(int j=13;j<frame.getHeight();j+=11)colors.add(frame.getPixel(i,j));
            check(colors.size()>40,"Check "+name+" frame, sampled "+colors.size()+" colors");
            try(FileOutputStream file=new FileOutputStream(new File(root,name+".png"))){
                check(frame.compress(Bitmap.CompressFormat.PNG,100,file),"PNG");
            }
        }finally{frame.recycle();}
        say("Captured "+name+" · "+v.frames+" frames · "+(v.compact?"composited":"native"));
    }
    void launch(){
        Intent request=new Intent(Intent.ACTION_MAIN).setClassName(getTargetContext().getPackageName(),Phone.class.getName())
            .addCategory(Intent.CATEGORY_LAUNCHER).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TASK);
        app=(Phone)startActivitySync(request);
        check(!app.failed&&app.stage!=null,"Loaded installed program");
        v=(Edition)app.stage;
        until(()->app.live&&v.getWidth()>0&&v.zoneCount>0&&app.hasWindowFocus(),"Stage");
        say("Display "+v.getWidth()+" × "+v.getHeight());
    }
    void reopen(){
        Phone old=app;
        ui(old::finish);
        until(old::isDestroyed,"Closed");
        launch();
    }
    @Override public void onStart(){
        boolean pass=false;Bundle results=new Bundle();
        try{
            check(Build.HARDWARE.startsWith("ranchu")||Build.HARDWARE.startsWith("goldfish"),"Use a disposable emulator");
            Context target=getTargetContext();
            PackageInfo p=target.getPackageManager().getPackageInfo(target.getPackageName(),PackageManager.GET_PERMISSIONS);
            check(p.requestedPermissions==null||p.requestedPermissions.length==0,"App permissions");
            root=target.getExternalFilesDir("proof");
            check(root!=null&&(root.isDirectory()||root.mkdirs()),"Proof folder");
            say("Android "+Build.VERSION.RELEASE+" · "+p.packageName+" · "+p.versionName);
            launch();new EditionChecks(this).run();
            check(!app.failed,"Host stayed active");
            pass=true;
            results.putString("stream","\nPASS  "+suite+"  "+count+" checks\n");
        }catch(Throwable failure){
            StringWriter message=new StringWriter();
            failure.printStackTrace(new PrintWriter(message));
            results.putString("stream","\nFAIL "+suite+"\n"+message);
        }finally{
            if(app!=null&&!app.isFinishing())ui(app::finish);
            finish(pass?Activity.RESULT_OK:Activity.RESULT_CANCELED,results);
        }
    }
}
