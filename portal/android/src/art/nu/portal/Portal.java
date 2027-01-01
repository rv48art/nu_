// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.portal;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.view.inputmethod.InputMethodManager;
import android.widget.Toast;

/** Dedicated host activity. Only the guest owns its Home UI, apps and file system. */
public final class Portal extends Activity implements Machine.Display {
    Machine machine;
    Panel panel;
    Apps apps;
    private PowerManager.OnThermalStatusChangedListener thermal;
    private boolean foreground,heat,keyboard,exited,ended,wasIme;
    private long opened;
    private final Handler main=new Handler(Looper.getMainLooper());
    private String failure;
    private int desiredHeight=1024;
    private final Runnable watchdog=new Runnable(){
        public void run(){
            if(!ended&&!machine.ready&&foreground&&SystemClock.elapsedRealtime()-opened>55000){
                panel.delayed=true;
                panel.invalidate();
            }
            if(!ended)main.postDelayed(this,5000);
        }
    };
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        if(Build.VERSION.SDK_INT>=33)setRecentsScreenshotEnabled(false);
        Window win=getWindow();
        win.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE|WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        if(Build.VERSION.SDK_INT>=30)win.setDecorFitsSystemWindows(false);
        apps=new Apps(this);
        panel=new Panel(this);
        setContentView(panel);
        if(Build.VERSION.SDK_INT>=30){
            panel.setOnApplyWindowInsetsListener((view,insets)->{
                Insets bars=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
                Insets ime=insets.getInsets(WindowInsets.Type.ime());
                boolean showing=insets.isVisible(WindowInsets.Type.ime());
                view.setPadding(bars.left,bars.top,bars.right,Math.max(bars.bottom,ime.bottom));
                if(keyboard&&!showing&&wasIme&&foreground)machine.post("I");
                wasIme=showing;
                view.post(this::viewport);
                return insets;
            });
        }
        thermal=s->{
            if(ended)return;
            boolean hot=s>=PowerManager.THERMAL_STATUS_SEVERE;
            if(hot!=heat){
                heat=hot;
                panel.hot=hot;
                if(machine!=null)machine.pause(heat||!foreground);
                panel.invalidate();
            }
        };
        startGuest();
        PowerManager power=getSystemService(PowerManager.class);
        if(power!=null)power.addThermalStatusListener(getMainExecutor(),thermal);
        panel.requestFocus();
    }
    private void startGuest(){
        failure=null;panel.failure=null;exited=false;ended=false;opened=SystemClock.elapsedRealtime();
        panel.boot="Preparing private storage";panel.showing=false;panel.delayed=false;
        panel.setContentDescription("nu_ Portal. Starting Linux.");
        machine=new Machine(this,this);
        machine.boot();
        if(heat)machine.pause(true);
        main.removeCallbacks(watchdog);main.postDelayed(watchdog,5000);
        panel.invalidate();
    }
    @Override protected void onResume(){
        super.onResume();foreground=true;
        if(exited){finishToHome();return;}
        if(!ended)machine.pause(heat);
        if(keyboard&&!heat)panel.post(()->keyboard(true));
    }
    @Override protected void onPause(){
        foreground=false;
        if(machine!=null&&!ended)machine.pause(true);
        super.onPause();
    }
    @Override protected void onDestroy(){
        main.removeCallbacksAndMessages(null);
        apps.dismiss();
        PowerManager pm=getSystemService(PowerManager.class);
        if(thermal!=null&&pm!=null)pm.removeThermalStatusListener(thermal);
        if(machine!=null&&!ended)machine.detach(true);
        super.onDestroy();
    }
    @Override public void onBackPressed(){
        if(ended){finishAndRemoveTask();return;}
        if(heat||!machine.ready){
            Intent intent=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            try{startActivity(intent);}catch(ActivityNotFoundException e){moveTaskToBack(true);}
            return;
        }
        if(keyboard){machine.post("I");keyboard(false);}
        else machine.post("B");
    }
    void displayControl(){
        if(heat){onBackPressed();return;}
        if(ended&&failure!=null){startGuest();return;}
        if(!machine.ready){onBackPressed();return;}
        machine.post("P");
    }
    void viewport(){
        if(machine==null||ended)return;
        int w=panel.usableWidth(),h=panel.usableHeight();
        if(w<=0||h<=0)return;
        int height=keyboard?Math.max(442,Math.min(1024,Math.round(h*512f/w))):1024;
        if(height!=desiredHeight){
            desiredHeight=height;
            machine.post("V "+height);
        }
        panel.rows=height;
        panel.invalidate();
    }
    @Override public void stage(String state){
        if(ended)return;
        if(state.equals("Input full")){
            Toast.makeText(this,"Linux is busy. Please enter a shorter line.",Toast.LENGTH_SHORT).show();return;
        }
        if(state.equals("Ready")){
            panel.showing=true;panel.delayed=false;
        }else{
            panel.boot=state;panel.showing=false;
            panel.setContentDescription("nu_ Portal. "+state+".");
            if(state.equals("Closing Linux")){opened=SystemClock.elapsedRealtime();panel.delayed=false;}
        }
        panel.invalidate();
    }
    @Override public void screen(){
        if(ended)return;
        panel.setContentDescription("nu_ OS, Linux. "+machine.view+". Back from Home opens nu_ Portal.");
        panel.invalidate();
    }
    @Override public void keyboard(boolean open){
        keyboard=open;
        InputMethodManager imm=getSystemService(InputMethodManager.class);
        if(open&&foreground&&!heat){
            panel.requestFocus();
            if(imm!=null){
                imm.restartInput(panel);
                panel.post(()->{if(keyboard&&foreground)imm.showSoftInput(panel,InputMethodManager.SHOW_IMPLICIT);});
            }
        }else if(!open&&imm!=null)imm.hideSoftInputFromWindow(panel.getWindowToken(),0);
        viewport();
    }
    @Override public void shelf(String mode){
        if(foreground&&!ended&&!heat&&machine.ready&&!isFinishing()&&!isDestroyed()&&!apps.showing()){
            keyboard(false);
            apps.show(mode);
        }
    }
    @Override public void closed(boolean safe,String explanation){
        apps.dismiss();ended=true;exited=safe;keyboard(false);main.removeCallbacks(watchdog);
        if(safe){if(foreground)finishToHome();return;}
        failure=explanation;panel.failure=explanation;panel.showing=false;panel.boot="Unable to start Linux";
        panel.setContentDescription("nu_ Portal. "+explanation+" Tap to retry. Back exits.");
        panel.invalidate();
    }
    private void finishToHome(){
        if(isFinishing())return;
        Intent intent=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        try{startActivity(intent);}catch(ActivityNotFoundException|SecurityException ignored){}
        finishAndRemoveTask();
    }
}
