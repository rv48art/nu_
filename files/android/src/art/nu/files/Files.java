// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class Files extends Activity{
    static final int OPEN=100,SAVE=101,PROGRAM=102,INK=0xfff5f5f4,DIM=0xffb3b3b2,MUTE=0xff989898;
    final ExecutorService queue=Executors.newSingleThreadExecutor();
    Typeface face;FrameLayout frame;LinearLayout body;
    Exchange engine;
    volatile boolean ended;
    boolean busy,home;
    Preview preview;
    File staged;
    ProgressBar bar;
    TextView readout;
    volatile long last;
    String result="",log="";
    boolean reading;

    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        face=getResources().getFont(art.nu.type.R.font.nu_mono);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        getWindow().setStatusBarColor(Color.BLACK);
        getWindow().setNavigationBarColor(Color.BLACK);
        if(Build.VERSION.SDK_INT>=30)getWindow().setDecorFitsSystemWindows(false);
        frame=new FrameLayout(this);
        frame.setBackgroundColor(Color.BLACK);
        if(Build.VERSION.SDK_INT>=30)frame.setOnApplyWindowInsetsListener((v,i)->{
            android.graphics.Insets a=i.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
            v.setPadding(a.left,a.top,a.right,a.bottom);return i;
        });
        setContentView(frame);
        try{
            Exchange.sweep(getCacheDir());
            engine=new Exchange(this);
            start();
            Intent intent=getIntent();
            if(Intent.ACTION_VIEW.equals(intent.getAction()))incoming(intent.getData());
            else if(Intent.ACTION_SEND.equals(intent.getAction())){
                Object uri=intent.getParcelableExtra(Intent.EXTRA_STREAM);
                if(uri instanceof Uri)incoming((Uri)uri);
            }
        }catch(Exception e){failure("Cannot open this file",e);}
    }
    void incoming(Uri uri){
        if(uri==null||!"content".equals(uri.getScheme()))return;
        if(checkUriPermission(uri,android.os.Process.myPid(),android.os.Process.myUid(),Intent.FLAG_GRANT_READ_URI_PERMISSION)!=android.content.pm.PackageManager.PERMISSION_GRANTED){
            toast("Use Choose a file to grant read access.");return;
        }
        open(uri);
    }
    int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    LinearLayout.LayoutParams lp(int w,int h){return new LinearLayout.LayoutParams(w<0?w:dp(w),h<0?h:dp(h));}
    LinearLayout.LayoutParams flex(){return new LinearLayout.LayoutParams(0,-2,1);}
    TextView text(String s,int size,int colour,boolean bold){
        TextView t=new TextView(this);
        t.setTypeface(face,bold?Typeface.BOLD:Typeface.NORMAL);t.setText(s);t.setTextColor(colour);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP,size);t.setIncludeFontPadding(false);
        t.setLineSpacing(dp(2),1.04f);return t;
    }
    LinearLayout row(){
        LinearLayout l=new LinearLayout(this);
        l.setOrientation(LinearLayout.HORIZONTAL);l.setGravity(Gravity.CENTER_VERTICAL);return l;
    }
    GradientDrawable bg(int colour,int stroke,int radius){
        GradientDrawable g=new GradientDrawable();g.setColor(colour);
        g.setCornerRadius(dp(radius));if(stroke!=0)g.setStroke(Math.max(1,dp(1)),stroke);return g;
    }
    void click(View v,Runnable r){
        v.setClickable(true);v.setFocusable(true);
        TypedValue t=new TypedValue();
        getTheme().resolveAttribute(android.R.attr.selectableItemBackground,t,true);
        if(t.resourceId!=0)v.setForeground(getDrawable(t.resourceId));
        v.setOnClickListener(x->r.run());
    }
    TextView button(String s,boolean filled,Runnable action){
        TextView b=text(s,14,filled?Color.BLACK:INK,true);
        b.setGravity(Gravity.CENTER);b.setPadding(dp(13),dp(13),dp(13),dp(13));
        b.setMinHeight(dp(52));b.setBackground(bg(filled?0xfffafafa:0xff101010,filled?0:0xff393939,13));
        click(b,action);return b;
    }
    void add(View v){body.addView(v,lp(-1,-2));}
    void gap(int h){body.addView(new Space(this),lp(-1,h));}
    void line(){View v=new View(this);v.setBackgroundColor(0xff242424);body.addView(v,new LinearLayout.LayoutParams(-1,Math.max(1,dp(1))));}
    void note(String s){TextView t=text(s,12,DIM,false);t.setLineSpacing(dp(4),1);add(t);}
    void toast(String s){Toast.makeText(this,s,Toast.LENGTH_LONG).show();}
    void page(String title,String link,Runnable action){
        stopPreview();frame.removeAllViews();
        LinearLayout box=new LinearLayout(this);box.setOrientation(LinearLayout.VERTICAL);
        int width=Math.min(getResources().getDisplayMetrics().widthPixels,dp(580));
        frame.addView(box,new FrameLayout.LayoutParams(width,-1,Gravity.CENTER_HORIZONTAL));
        LinearLayout top=row();top.setPadding(dp(23),dp(7),dp(16),dp(3));
        top.addView(text(title,21,INK,true),flex());
        if(link!=null){
            TextView t=text(link,13,INK,false);t.setPadding(dp(9),dp(14),dp(9),dp(14));
            t.setMinHeight(dp(48));t.setGravity(Gravity.CENTER);click(t,action);
            top.addView(t);
        }
        box.addView(top,lp(-1,-2));
        ScrollView scroll=new ScrollView(this);
        scroll.setVerticalScrollBarEnabled(false);
        box.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(23),dp(8),dp(23),dp(26));scroll.addView(body);
    }
    void guide(){
        new AlertDialog.Builder(this).setTitle("nu_ Files")
            .setMessage("Open everyday files, including PDFs, text, code and photos. Read text from supported documents, list archive entries or inspect bytes. Save a nu_ copy or reopen it to restore the original bytes.\n\nEach export uses Android’s file picker. An online storage provider may sync files you save there.\n\nThe checks detect damage. They cannot tell you who made the file. Only export programs you trust.\n\nUp to 8 GiB with free space for private work copies. Temporary files are removed when closed.")
            .setPositiveButton("Done",null).show();
    }
    void start(){
        home=true;busy=false;staged=null;result=log="";reading=false;
        page("nu_ Files","Guide",this::guide);
        engine.drop();
        gap(5);
        Glyph hero=new Glyph(this,0);
        body.addView(hero,lp(-1,getResources().getConfiguration().screenHeightDp<710?100:134));
        gap(13);
        TextView h=text("File & media encoder",20,INK,true);h.setGravity(Gravity.CENTER);add(h);
        gap(9);
        TextView sub=text("Read everyday files or make\na nu_ copy.",13,DIM,false);
        sub.setGravity(Gravity.CENTER);sub.setLineSpacing(dp(4),1);add(sub);gap(21);
        add(button("Choose a file",true,()->choose("*/*")));gap(28);
        TextView title=text("FORMATS",11,MUTE,true);title.setLetterSpacing(.15f);add(title);gap(9);
        String[] pick={"","image/*","audio/*","video/*","*/*","*/*"};
        for(int i=1;i<=5;i++){
            int k=i;line();LinearLayout l=row();
            l.addView(new Glyph(this,i),lp(25,25));l.addView(new Space(this),lp(14,1));
            l.addView(text(engine.codec.label[i],14,INK,false),flex());
            l.addView(text("."+engine.codec.type[i],13,DIM,false));l.addView(new Space(this),lp(14,1));
            l.addView(text("›",22,DIM,false));l.setMinimumHeight(dp(54));
            l.setContentDescription(engine.codec.label[i]+"   ."+engine.codec.type[i]);
            click(l,()->choose(pick[k]));add(l);
        }
        line();gap(15);note("Works offline. Originals stay in place.");
    }
    void choose(String mime){pick(mime,OPEN);}
    void pick(String mime,int request){
        try{
            Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(mime);
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivityForResult(i,request);
        }catch(ActivityNotFoundException e){toast("Open Android Files and share a file with nu_ Files.");}
    }
    void stopPreview(){if(preview!=null){preview.close();preview=null;}}
    void update(long done,long size)throws IOException{
        engine.check();
        long now=SystemClock.elapsedRealtime();
        if(now-last<150&&done!=size)return;
        last=now;
        runOnUiThread(()->{
            if(!busy||ended||readout==null)return;
            bar.setIndeterminate(size<=0);
            if(size>0)bar.setProgress((int)(done*1000/size));
            readout.setText(size>0?size(done)+" / "+size(size):size(done));
        });
    }
    interface Job{void run()throws Exception;}
    void work(String activity,Job job,Runnable next){
        if(busy||ended)return;
        last=0;home=false;busy=true;engine.cancelled=false;
        page("nu_ Files",null,null);gap(54);add(text(activity,19,INK,true));gap(22);
        bar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        bar.setIndeterminate(true);bar.setMax(1000);add(bar);
        gap(18);readout=text("Working locally",13,DIM,false);add(readout);
        gap(22);note("Keep nu_ Files open until the operation finishes.");
        queue.execute(()->{
            try{
                job.run();
                runOnUiThread(()->{if(!ended){busy=false;next.run();}});
            }catch(Exception|OutOfMemoryError error){
                runOnUiThread(()->{if(!ended){busy=false;failure("Could not finish",error);}});
            }
        });
    }
    void failure(String label,Throwable error){
        home=false;busy=false;
        page("nu_ Files",null,null);gap(32);add(text(label,21,INK,true));gap(12);
        String msg=error instanceof IOException||error instanceof IllegalArgumentException?error.getMessage():null;
        if(msg==null||msg.length()>160||msg.contains("/")||msg.contains("\\"))msg="Try a different file or export the original.";
        note(msg);gap(26);
        if(engine!=null&&engine.data!=null&&engine.info!=null)add(button("Back to file",true,this::details));
        gap(12);add(button(engine==null?"Close":"Choose another file",false,()->{if(engine!=null)start();else finish();}));
    }
    void open(Uri u){result="";work("Reading file",()->engine.open(u,this::update),this::details);}
    void openExample(InputStream f,String name){work("Reading file",()->engine.stage(f,name,this::update),this::details);}
    static String size(long n){
        if(n<1024)return n+" B";
        double v=n;String unit="B";
        for(String t:new String[]{"KiB","MiB","GiB"}){if(v<1024)break;v/=1024;unit=t;}
        return String.format(Locale.ROOT,"%.1f %s",v,unit);
    }
    void details(){
        home=false;busy=false;reading=false;log="";
        page("nu_ Files","Close",this::start);
        Container.Info i=engine.info;
        if(i==null||engine.data==null){start();return;}
        gap(15);
        LinearLayout r=row();
        r.addView(new Glyph(this,i.kind),lp(33,33));r.addView(new Space(this),lp(13,1));
        TextView title=text(i.title,19,INK,true);title.setMaxLines(3);title.setEllipsize(TextUtils.TruncateAt.END);
        r.addView(title,flex());add(r);gap(11);
        note((engine.encoded?"."+i.type+"   /   ":"")+i.ext.toUpperCase(Locale.ROOT)+"   ·   "+size(i.size));
        gap(18);
        preview=new Preview(this,i,engine.data);
        preview.attach();
        if(!engine.notice.isEmpty()){note(engine.notice);gap(12);}
        if(!result.isEmpty()){
            TextView t=text(result,13,INK,false);
            t.setPadding(dp(14),dp(12),dp(14),dp(12));t.setBackground(bg(0xff202020,0,10));add(t);gap(16);
        }
        if(engine.encoded){
            add(text("Checksums matched",13,INK,true));gap(8);
            note(i.kind==4?"Open programs only if you trust their source.":"The original bytes are ready to restore.");gap(17);
            add(button("Export original  ."+i.ext,true,()->request(i.ext)));
        }else add(button("Save as  ."+i.type,true,()->request(i.type)));
        List<String> options=new ArrayList<>();
        for(String ext:new String[]{"png","jpg","webp","wav","mp4","nub"})if(engine.target(ext)>0)options.add(ext);
        if(!options.isEmpty()){
            gap(24);add(text("CONVERT",11,MUTE,true));gap(10);
            LinearLayout actions=row();
            for(String ext:options){
                if(actions.getChildCount()>0)actions.addView(new Space(this),lp(9,1));
                String label=ext.equals("nub")?"Build .nub":ext.toUpperCase(Locale.ROOT);
                actions.addView(button(label,false,()->request(ext)),flex());
            }
            add(actions);gap(10);
            if(i.kind==1)note("Picture exports use a single frame and omit metadata.");
            if(i.kind==3)note("WAV extracts the first sound track. MP4 keeps compatible video and AAC audio.");
            if(i.kind==4)note("Compile a nu_ VM program locally. No program is run.");
        }
        gap(22);line();gap(18);
        add(button("Read with nu_",false,this::sample));
        gap(9);note("Pass this file to Read.nu or to a program you choose.");
        gap(22);line();gap(16);
        add(text("SHA-256",11,MUTE,true));gap(8);
        TextView hash=text(i.hash,12,DIM,false);hash.setTextIsSelectable(true);add(hash);
        gap(14);note("A checksum checks for damage. It does not identify a publisher.");
    }
    void sample(){
        try{reader(FileProgram.sample(this));}
        catch(IOException e){failure("Cannot load Read.nu",e);}
    }
    void reader(FileProgram program){
        reading=true;home=false;
        page("Read with nu_","Back",this::details);
        gap(20);add(text("INPUT",11,MUTE,true));gap(8);
        add(text(engine.info.original(),17,INK,true));gap(6);note(size(engine.info.size));
        gap(20);line();gap(20);add(text(program.supplied?"YOUR PROGRAM":"BUILT-IN PROGRAM",11,MUTE,true));gap(8);
        add(text(program.name,17,INK,true));gap(9);
        if(program.supplied)note("Review this program before running it. It can read the selected file. Only run code you trust.");
        else note("Read.nu reports file details, the number of records and the total payload size.");
        gap(10);
        TextView src=text(program.source.length()>3200?program.source.substring(0,3200)+"\n…":program.source,12,INK,false);
        src.setTextIsSelectable(true);src.setPadding(dp(13),dp(13),dp(13),dp(13));src.setBackground(bg(0xff171717,0,10));
        src.setVisibility(View.GONE);
        TextView toggle=button(program.source.length()>3200?"Preview code":"View code",false,()->{});
        click(toggle,()->{
            boolean view=src.getVisibility()==View.GONE;
            src.setVisibility(view?View.VISIBLE:View.GONE);
            toggle.setText(view?"Hide code":(program.source.length()>3200?"Preview code":"View code"));
        });
        add(toggle);gap(8);add(src);
        add(button("Choose a .nu program",false,()->pick("*/*",PROGRAM)));
        gap(20);add(text("RUN LOCALLY",11,MUTE,true));gap(12);
        String[] labels={"File details","Text lines","Raw bytes"};
        for(int i=0;i<3;i++){
            int mode=i;
            add(button(labels[i],i==0,()->confirm(program,mode)));gap(9);
        }
        note("Text up to 4 MiB. Bytes up to 1 MiB. Up to 8,192 records. Output stays on this screen.");
    }
    void confirm(FileProgram p,int mode){
        if(!p.supplied){run(p,mode);return;}
        new AlertDialog.Builder(this).setTitle("Run this nu_ program?")
            .setMessage(p.name+"\nSHA-256  "+p.shortHash+"…\n\nRead "+new String[]{"file details","text lines","raw bytes"}[mode]+" from "+engine.info.original()+"? Only continue if you trust this source.")
            .setNegativeButton("Cancel",null).setPositiveButton("Run locally",(d,b)->run(p,mode)).show();
    }
    void run(FileProgram p,int mode){
        log="";
        work("Reading with nu_",()->log=p.run(engine,mode,this::update),()->output(p,mode));
    }
    void output(FileProgram p,int mode){
        reading=true;page("Output","File",this::details);
        gap(18);add(text(p.name,19,INK,true));gap(9);
        note(engine.info.original()+"   /   "+new String[]{"Info","Lines","Bytes"}[mode]);
        gap(21);TextView out=text(log,14,INK,false);
        out.setTextIsSelectable(true);out.setPadding(dp(15),dp(15),dp(15),dp(15));
        out.setBackground(bg(0xff171717,0,12));add(out);gap(20);
        add(button("Change input mode",true,()->reader(p)));gap(10);
        add(button("Back to file",false,this::details));
    }
    void request(String ext){
        Container.Info i=engine.info;
        if(i.kind==Container.PROGRAM&&!ext.equals(i.type)){
            new AlertDialog.Builder(this).setTitle("Export program?")
                .setMessage("Only save programs you trust. nu_ Files will not open, run or install this program.")
                .setNegativeButton("Cancel",null).setPositiveButton("Export", (d,b)->prepare(ext,true)).show();
        }else prepare(ext,false);
    }
    void prepare(String ext,boolean confirm){
        result="";staged=null;
        work(engine.target(ext)==-1?"Encoding and verifying":"Preparing export",()->staged=engine.prepare(ext,confirm,this::update),()->{
            try{
                Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).setType(engine.mime(ext))
                    .addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE,engine.info.title+"."+ext);
                startActivityForResult(i,SAVE);
            }catch(ActivityNotFoundException e){failure("No Android file picker",e);}
        });
    }
    @Override protected void onActivityResult(int request,int code,Intent data){
        super.onActivityResult(request,code,data);
        Uri uri=data==null?null:data.getData();
        if(code!=RESULT_OK||uri==null){if(request==SAVE){discard();details();}return;}
        if(request==OPEN)open(uri);
        if(request==PROGRAM&&reading&&engine.info!=null){
            final FileProgram[] p={null};
            work("Reading source",()->p[0]=FileProgram.selected(engine,uri),()->reader(p[0]));
        }
        if(request==SAVE&&staged!=null){
            String ext=Container.ext(staged.getName());
            work("Saving file",()->engine.save(uri,staged,this::update),()->{
                discard();result="Saved  "+engine.info.title+"."+ext;details();
            });
        }
    }
    void discard(){if(staged!=null&&!staged.equals(engine.data))staged.delete();staged=null;}
    @Override public void onBackPressed(){
        if(busy){toast("Wait for the file operation to finish.");return;}
        if(reading&&engine!=null&&engine.info!=null){details();return;}
        if(!home&&engine!=null){start();return;}finish();
    }
    @Override public void onConfigurationChanged(android.content.res.Configuration config){
        super.onConfigurationChanged(config);
        if(frame!=null&&frame.getChildCount()!=0){
            View box=frame.getChildAt(0);
            ViewGroup.LayoutParams layout=box.getLayoutParams();
            layout.width=Math.min(getResources().getDisplayMetrics().widthPixels,dp(580));box.setLayoutParams(layout);
        }
    }
    @Override protected void onPause(){super.onPause();if(preview!=null)preview.pause();}
    @Override protected void onDestroy(){
        ended=true;stopPreview();
        if(engine!=null){engine.cancelled=true;queue.execute(()->engine.close());}
        queue.shutdown();
        super.onDestroy();
    }
}
