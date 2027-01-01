// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.content.res.*;
import android.graphics.*;
import android.media.*;
import android.os.*;
import android.util.Base64;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.time.*;
import java.util.*;

public final class Phone extends Activity implements NuScene.Output {
    NuScene vm;
    Stage stage;
    long day;
    int version;
    SharedPreferences saves;
    boolean live,failed;
    void fit(){
        Window window=getWindow();
        if(Build.VERSION.SDK_INT>=30){
            window.setDecorFitsSystemWindows(false);
            WindowInsetsController c=window.getInsetsController();
            if(c!=null){c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);c.hide(WindowInsets.Type.systemBars());}
        }else window.getDecorView().setSystemUiVisibility(5894);
    }
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        setVolumeControlStream(AudioManager.STREAM_MUSIC);
        Window window=getWindow();window.setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(Color.BLACK));
        window.setStatusBarColor(Color.BLACK);window.setNavigationBarColor(Color.BLACK);
        if(Build.VERSION.SDK_INT>=28){
            WindowManager.LayoutParams p=window.getAttributes();
            p.layoutInDisplayCutoutMode=WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            window.setAttributes(p);
        }
        day=LocalDate.now().toEpochDay();
        saves=getSharedPreferences("edition",MODE_PRIVATE);
        try{
            byte[] code=NuScene.read(getAssets().open("main.nub"),1048576);
            vm=new NuScene(code,this);stage=new Edition(this,vm);
            stage.setFocusableInTouchMode(true);stage.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_YES);
            if(Build.VERSION.SDK_INT>=30)stage.setOnApplyWindowInsetsListener((v,a)->{
                Insets i=a.getInsets(WindowInsets.Type.displayCutout());v.setPadding(i.left,i.top,i.right,i.bottom);return a;
            });
            setContentView(stage);fit();stage.requestFocus();
            byte[] state=restore();
            try{vm.boot(state,day);}
            catch(RuntimeException e){
                if(state==null)throw e;
                // Keep the broken save available for diagnosis without reloading it.
                saves.edit().putString("previous",Base64.encodeToString(state,Base64.NO_WRAP)).remove("data").apply();
                vm=new NuScene(code,this);stage.vm=vm;vm.boot(null,day);
                message("Saved session could not be loaded. Starting fresh.");
            }
        }catch(Exception|LinkageError e){failure(e);}
    }
    byte[] restore(){
        try{
            String text=saves.getString("data","");
            return text.isEmpty()||text.length()>7000?null:Base64.decode(text,Base64.NO_WRAP);
        }catch(RuntimeException e){return null;}
    }
    @Override public void save(byte[] state){saves.edit().putString("data",Base64.encodeToString(state,Base64.NO_WRAP)).apply();}
    @Override public void signal(String name,NuScene data){
        if(name.equals("exit")){finish();return;}
        if(name.equals("note")){message(data.words());return;}
        if(name.equals("awake")){stage.setKeepScreenOn(data.take()!=0);return;}
        stage.signal(name,data);
    }
    void message(String s){Toast.makeText(this,s,Toast.LENGTH_SHORT).show();}
    void dispatch(int kind,int code,int x,int y,int pointer,int delta,int power,int value){
        if(failed||stage==null||vm==null)return;
        try{
            vm.event(kind,code,x,y,pointer,delta,power,day,SystemClock.uptimeMillis(),value);
            if(kind!=NuScene.TICK)stage.invalidate();
        }catch(RuntimeException e){failure(e);}
    }
    void failure(Throwable t){
        if(failed)return;
        failed=true;live=false;
        android.util.Log.e("nu_scene","Cannot show signed program",t);
        if(stage!=null)stage.pauseHost();
        TextView message=new TextView(this);
        message.setTypeface(getResources().getFont(art.nu.type.R.font.nu_mono));
        message.setText("nu_\\n\\nUnable to open the bundled program.\\nClose this app and check its installation.".replace("\\n","\n"));
        message.setTextColor(Color.WHITE);message.setTextSize(18);message.setGravity(Gravity.CENTER);
        message.setPadding(26,32,26,32);setContentView(message);
    }
    @Override protected void onResume(){
        super.onResume();fit();day=LocalDate.now().toEpochDay();
        if(stage!=null&&!failed){live=true;stage.resumeHost();dispatch(NuScene.RESUME,0,0,0,0,0,0,0);}
    }
    @Override protected void onPause(){
        if(stage!=null&&!failed){
            live=false;stage.release();dispatch(NuScene.PAUSE,0,0,0,0,0,0,0);stage.pauseHost();
        }
        super.onPause();
    }
    @Override protected void onDestroy(){if(stage!=null)stage.closeHost();super.onDestroy();}
    @Override public void onWindowFocusChanged(boolean f){super.onWindowFocusChanged(f);if(f)fit();else if(stage!=null&&!failed)stage.release();}
    @Override public void onBackPressed(){if(failed)finish();else dispatch(NuScene.BACK,0,0,0,0,0,0,0);}
    @Override public boolean onKeyDown(int key,KeyEvent e){
        if(stage!=null&&!failed&&stage.key(true,key,e))return true;
        return super.onKeyDown(key,e);
    }
    @Override public boolean onKeyUp(int key,KeyEvent e){
        if(stage!=null&&!failed&&stage.key(false,key,e))return true;
        return super.onKeyUp(key,e);
    }
    @Override protected void onActivityResult(int request,int code,Intent data){
        super.onActivityResult(request,code,data);
        if(stage!=null&&!failed)stage.result(request,code==RESULT_OK?data:null);
    }
}
