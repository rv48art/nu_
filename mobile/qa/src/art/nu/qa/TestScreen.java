// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.qa;

import android.app.*;
import android.content.*;
import android.content.pm.ActivityInfo;
import android.os.*;
import android.view.*;
import android.util.DisplayMetrics;
import java.util.concurrent.atomic.AtomicReference;

/** App-owned view test. Does not launch an Android task, request a display or capture other windows. */
public final class TestScreen implements AutoCloseable {
    private Instrumentation instrumentation;
    private Activity activity;
    private int width,height;
    public Activity open(Instrumentation runner, Intent intent){
        Context target=runner.getTargetContext();
        String app=target.getPackageName();
        ComponentName item=intent.getComponent();
        if(item==null||!app.equals(item.getPackageName())||
           !(app.equals("art.nu.guard")&&item.getClassName().equals("art.nu.guard.Guard")||
             app.equals("art.nu.home")&&item.getClassName().equals("art.nu.home.Home")))
            throw new IllegalArgumentException("Only a nu_ target activity may run here");
        instrumentation=runner;
        AtomicReference<Throwable> fail=new AtomicReference<>();
        runner.runOnMainSync(()->{
            try{
                ActivityInfo info=target.getPackageManager().getActivityInfo(item,0);
                Application application=(Application)target.getApplicationContext();
                Class<?> klass=target.getClassLoader().loadClass(info.name);
                DisplayMetrics mode=target.getResources().getDisplayMetrics();
                width=Math.min(mode.widthPixels,mode.heightPixels);
                height=Math.max(mode.widthPixels,mode.heightPixels);
                if(width<320||height<600||1L*width*height>10000000)throw new IllegalStateException("Unsupported view size");
                Activity a=runner.newActivity(klass,target,null,application,intent,info,app,null,null,null);
                a.setTheme(info.getThemeResource());
                runner.callActivityOnCreate(a,null);
                activity=a;
                if(a.getWindow().getDecorView().isAttachedToWindow())
                    throw new IllegalStateException("Unexpected attached window");
            }catch(Throwable problem){fail.set(problem);}
        });
        if(fail.get()!=null)throw new AssertionError("Could not initialise the test view",fail.get());
        Bundle note=new Bundle();
        note.putString("stream","PASS  App-only view rendered in memory, no window launch  "+width+" x "+height+"\n");
        runner.sendStatus(1,note);
        return activity;
    }
    public void layout(View root){
        if(root==null||root.isAttachedToWindow()||root.getWindowToken()!=null)
            throw new IllegalStateException("Only an isolated view may be drawn");
        root.forceLayout();
        root.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),
                     View.MeasureSpec.makeMeasureSpec(height,View.MeasureSpec.EXACTLY));
        root.layout(0,0,width,height);
    }
    @Override public void close(){
        if(activity!=null){
            instrumentation.runOnMainSync(()->instrumentation.callActivityOnDestroy(activity));
            activity=null;
        }
    }
}
