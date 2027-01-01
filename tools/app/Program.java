// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.Activity;
import android.os.Bundle;
import android.os.Build;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Typeface;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.io.*;

/** A one-program nu_ host. No exported services, network or filesystem permissions. */
public final class Program extends Activity {
    private Typeface face;
    private LinearLayout root;
    private TextView result,status;
    private Thread worker;
    private int dp(int n){return Math.round(getResources().getDisplayMetrics().density*n);}
    private TextView text(String value,int sp,int color,boolean bold){
        TextView t=new TextView(this);
        t.setText(value);t.setTextColor(color);t.setTextSize(sp);
        t.setTypeface(face,bold?Typeface.BOLD:Typeface.NORMAL);t.setLineSpacing(dp(4),1.04f);
        return t;
    }
    private void pad(){
        int side=Math.max(dp(22),(getResources().getDisplayMetrics().widthPixels-dp(660))/2);
        root.setPadding(side,dp(28),side,dp(24));
    }
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        face=Typeface.createFromAsset(getAssets(),"NuMono-Regular.ttf");
        getWindow().setStatusBarColor(Color.BLACK);
        getWindow().setNavigationBarColor(Color.BLACK);
        FrameLayout screen=new FrameLayout(this);
        screen.setBackgroundColor(Color.BLACK);
        if(Build.VERSION.SDK_INT>=30){
            getWindow().setDecorFitsSystemWindows(false);
            screen.setOnApplyWindowInsetsListener((v,insets)->{
                android.graphics.Insets a=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
                v.setPadding(a.left,a.top,a.right,a.bottom);return insets;
            });
        }
        root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);pad();
        screen.addView(root,new FrameLayout.LayoutParams(-1,-1));
        root.addView(text("nu_   /   OUTPUT",13,0xffaaaaaa,false));
        TextView title=text(getTitle().toString(),27,Color.WHITE,true);
        title.setPadding(0,dp(9),0,dp(22));title.setMaxLines(3);
        title.setEllipsize(android.text.TextUtils.TruncateAt.END);
        root.addView(title);
        ScrollView scroll=new ScrollView(this);
        scroll.setBackgroundColor(0xff151515);
        result=text("",17,0xfff8f8f7,false);result.setTextIsSelectable(true);
        result.setPadding(dp(17),dp(17),dp(17),dp(17));
        scroll.addView(result,new ScrollView.LayoutParams(-1,-2));
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        status=text("Running locally",12,0xffaeaeae,false);
        status.setPadding(0,dp(17),0,0);root.addView(status);
        setContentView(screen);
        worker=new Thread(this::runProgram,"nu-program");
        worker.start();
    }
    @Override public void onConfigurationChanged(Configuration c){super.onConfigurationChanged(c);pad();}
    @Override public void onDestroy(){if(worker!=null)worker.interrupt();super.onDestroy();}
    private void complete(String value,String note){
        runOnUiThread(()->{
            if(isDestroyed()||isFinishing())return;
            result.setText(value);status.setText(note);
        });
    }
    private void runProgram(){
        try(InputStream f=getAssets().open("program.nub");ByteArrayOutputStream data=new ByteArrayOutputStream()){
            byte[] buf=new byte[8192];
            for(int n;(n=f.read(buf))!=-1;){
                if(n==0||data.size()+n>1048576)throw new IOException();
                data.write(buf,0,n);
            }
            List<Object> out=new Machine(data.toByteArray()).execute();
            StringBuilder sb=new StringBuilder();
            for(Object v:out)sb.append(v).append('\n');
            complete(out.isEmpty()?"Program completed without printed output.":sb.toString(),"Completed    /    Hold text to copy");
        }catch(Exception|OutOfMemoryError error){
            complete("Check your program and its inputs, then build it again.","Program stopped");
        }
    }
}
