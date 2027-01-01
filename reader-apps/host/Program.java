// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;

import art.nu.files.Container;
import android.app.*;
import android.content.*;
import android.content.res.Configuration;
import android.database.Cursor;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.provider.OpenableColumns;
import android.view.*;
import android.widget.*;
import java.io.*;

public final class Program extends Activity {
    private static final int PICK=11;
    private LinearLayout root;
    private TextView result,status;
    private Button choose;
    private ScrollView scroll;
    private Typeface face;
    private int mode;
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
        int top=dp(getResources().getConfiguration().orientation==Configuration.ORIENTATION_LANDSCAPE?9:24);
        root.setPadding(side,top,side,top);
    }
    private GradientDrawable box(int color){
        GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(13));return d;
    }
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        try(InputStream f=getAssets().open("mode.bin")){
            mode=f.read();if(mode<0||mode>2||f.read()!=-1)throw new IOException();
        }catch(IOException e){finish();return;}
        face=Typeface.createFromAsset(getAssets(),"NuMono-Regular.ttf");
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        getWindow().setStatusBarColor(Color.BLACK);getWindow().setNavigationBarColor(Color.BLACK);
        FrameLayout screen=new FrameLayout(this);screen.setBackgroundColor(Color.BLACK);
        if(Build.VERSION.SDK_INT>=30){
            getWindow().setDecorFitsSystemWindows(false);
            screen.setOnApplyWindowInsetsListener((v,insets)->{
                android.graphics.Insets a=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
                v.setPadding(a.left,a.top,a.right,a.bottom);return insets;
            });
        }
        root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);pad();
        screen.addView(root,new FrameLayout.LayoutParams(-1,-1));
        root.addView(text("nu_   /   "+Reader.MODES[mode]+"   /   "+Reader.SIZES[mode],13,0xffb3b3b3,false));
        TextView title=text(getTitle().toString(),27,Color.WHITE,true);
        title.setPadding(0,dp(6),0,dp(12));title.setMaxLines(1);
        title.setEllipsize(android.text.TextUtils.TruncateAt.END);root.addView(title);
        scroll=new ScrollView(this);scroll.setBackground(box(0xff141517));
        result=text("Select one file to read. The program runs on this device and leaves the original unchanged.",16,0xffeeeeee,false);
        result.setTextIsSelectable(true);result.setPadding(dp(15),dp(15),dp(15),dp(15));
        scroll.addView(result,new ScrollView.LayoutParams(-1,-2));root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        status=text("Choose a local file or a nu_ copy.",13,0xffbcbcbc,false);
        status.setMaxLines(2);status.setEllipsize(android.text.TextUtils.TruncateAt.MIDDLE);
        status.setPadding(0,dp(12),0,dp(12));root.addView(status);
        choose=new Button(this);choose.setAllCaps(false);choose.setText("Choose a file");choose.setTextSize(16);
        choose.setTypeface(face,Typeface.BOLD);choose.setBackground(box(0xfffafafa));choose.setTextColor(0xff101010);
        choose.setOnClickListener(v->pick());root.addView(choose,new LinearLayout.LayoutParams(-1,dp(51)));
        setContentView(screen);
    }
    @Override public void onConfigurationChanged(Configuration c){super.onConfigurationChanged(c);pad();}
    @Override public void onDestroy(){if(worker!=null)worker.interrupt();super.onDestroy();}
    private void pick(){
        if(worker!=null)return;
        try{
            Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                  .setType("*/*").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            i.putExtra(Intent.EXTRA_LOCAL_ONLY,true);
            startActivityForResult(i,PICK);
        }catch(ActivityNotFoundException e){status.setText("The Android file picker is unavailable.");}
    }
    @Override protected void onActivityResult(int request,int code,Intent data){
        super.onActivityResult(request,code,data);
        if(request!=PICK||code!=RESULT_OK||data==null||worker!=null)return;
        Uri uri=data.getData();
        if(uri==null||!"content".equals(uri.getScheme())||uri.getAuthority()==null||data.getClipData()!=null){
            status.setText("Choose one file from the Android picker.");return;
        }
        choose.setEnabled(false);choose.setAlpha(.45f);
        status.setText("Checking the selected file…");result.setText("");
        worker=new Thread(()->read(uri),"nu-reader");
        worker.start();
    }
    private void complete(String value,String note){
        runOnUiThread(()->{
            if(isDestroyed()||isFinishing())return;
            worker=null;choose.setEnabled(true);choose.setAlpha(1);
            choose.setText("Choose another file");
            result.setText(value);status.setText(note);scroll.scrollTo(0,0);
        });
    }
    private void read(Uri uri){
        try(InputStream f=getAssets().open("program.nub");ByteArrayOutputStream data=new ByteArrayOutputStream();
            InputStream types=getAssets().open("types.tsv")){
            byte[] buf=new byte[8192];
            for(int n;(n=f.read(buf))!=-1;){
                if(n==0||data.size()+n>1048576)throw new IOException();
                data.write(buf,0,n);
            }
            String name="Input.bin";
            ContentResolver resolver=getContentResolver();
            try(Cursor c=resolver.query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){
                if(c!=null&&c.moveToFirst()&&!c.isNull(0)){
                    String s=c.getString(0);
                    if(s!=null&&s.length()<=512&&s.indexOf('/')<0&&s.indexOf('\\')<0)name=s;
                }
            }
            Reader app=new Reader(data.toByteArray(),mode);
            String out;
            try(InputStream input=resolver.openInputStream(uri)){
                if(input==null)throw new FileNotFoundException();
                out=app.read(input,name,new Container(types));
            }
            complete(out.isEmpty()?"Program completed without printed output.":out,app.description());
        }catch(IOException e){
            String message=e.getMessage();
            complete(message!=null&&message.length()<120&&message.indexOf('/')<0?message:"Could not read the file. Check its size, type and permissions.","File was not processed.");
        }catch(Exception|OutOfMemoryError error){
            complete("Check your program, the input format and available memory.","Program stopped.");
        }
    }
}
