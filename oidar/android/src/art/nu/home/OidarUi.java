// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.res.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.os.*;
import android.text.TextUtils;
import android.util.LruCache;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.util.*;
import java.util.concurrent.*;
import java.io.*;
import static android.view.Gravity.*;

/** Shared Oidar typography, original transport symbols and asynchronous cover cache. */
abstract class OidarUi extends Activity {
    static final int ALL=-1,AUTO=-2,INK=0xff0b0b0b,BASE=0xff111112,PANEL=0xff1d1d1f,ALT=0xff272729,
        LINE=0xff353537,FG=0xfff7f5f2,MID=0xffb3b1b2,DIM=0xff929192,GOLD=0xffffa265;
    static final ExecutorService ART=Executors.newFixedThreadPool(2);
    static final LruCache<String,Bitmap> images=new LruCache<String,Bitmap>(14*1024*1024){
        protected int sizeOf(String key,Bitmap image){return image.getAllocationByteCount();}
    };
    Typeface regular,med,heavy;
    final Handler ui=new Handler(Looper.getMainLooper());
    LinearLayout root,body,bar,nav,mini;
    FrameLayout area;
    ScrollView scroll;
    int side;
    boolean wide;
    int dp(float d){return (int)(d*getResources().getDisplayMetrics().density+.5f);}
    int width(){return getResources().getConfiguration().screenWidthDp;}
    int height(){return getResources().getConfiguration().screenHeightDp;}
    int n(int value){return value<=0?value:dp(value);}
    LinearLayout.LayoutParams lp(int w,int h){return new LinearLayout.LayoutParams(n(w),n(h));}
    LinearLayout.LayoutParams weight(int height){return new LinearLayout.LayoutParams(0,n(height),1);}
    LinearLayout row(){LinearLayout r=new LinearLayout(this);r.setGravity(CENTER_VERTICAL);r.setBaselineAligned(false);return r;}
    LinearLayout col(){LinearLayout r=new LinearLayout(this);r.setOrientation(LinearLayout.VERTICAL);return r;}
    void full(LinearLayout v,View child){v.addView(child,lp(ALL,AUTO));}
    void add(View child){full(body,child);}
    void grow(LinearLayout v,View child){v.addView(child,weight(AUTO));}
    void pad(View v,int x,int y){v.setPadding(dp(x),dp(y),dp(x),dp(y));}
    void space(LinearLayout view,int len){view.addView(new Space(this),view.getOrientation()==LinearLayout.HORIZONTAL?lp(len,1):lp(1,len));}
    void gap(int amount){space(body,amount);}
    TextView text(String value,float size,int color,boolean bold){
        TextView t=new TextView(this);t.setTextColor(color);t.setTextSize(size);t.setTypeface(bold?med:regular);
        t.setGravity(START|CENTER_VERTICAL);t.setIncludeFontPadding(false);t.setLineSpacing(dp(2),1);
        t.setText(value);return t;
    }
    TextView title(String value,float size){
        TextView t=text(value,size,FG,true);t.setTypeface(heavy);t.setLetterSpacing(-.038f);return t;
    }
    TextView tag(String value,int tint){
        TextView t=text(value.toUpperCase(Locale.ROOT),10,tint,true);t.setLetterSpacing(.15f);return t;
    }
    TextView trim(TextView t,int max){t.setMaxLines(max);t.setEllipsize(TextUtils.TruncateAt.END);return t;}
    GradientDrawable shape(int color,int r,int stroke){
        GradientDrawable g=new GradientDrawable();g.setColor(color);g.setCornerRadius(dp(r));
        if(stroke!=0)g.setStroke(Math.max(1,dp(.65f)),stroke);return g;
    }
    void click(View v,String label,int bg,int radius,int border,Runnable action){
        v.setContentDescription(label);v.setFocusable(true);v.setClickable(true);
        v.setBackground(new RippleDrawable(ColorStateList.valueOf(0x35bbbbbb),shape(bg,radius,border),shape(Color.WHITE,radius,0)));
        v.setOnClickListener(it->action.run());
        v.setAccessibilityDelegate(new View.AccessibilityDelegate(){
            @Override public void onInitializeAccessibilityNodeInfo(View view,android.view.accessibility.AccessibilityNodeInfo info){
                super.onInitializeAccessibilityNodeInfo(view,info);info.setClassName("android.widget.Button");
            }
        });
    }
    TextView pill(String label,boolean primary,Runnable action){
        TextView t=text(label,15,primary?INK:FG,true);t.setGravity(CENTER);pad(t,13,9);
        t.setMinimumHeight(dp(48));click(t,label,primary?GOLD:ALT,32,0,action);return t;
    }
    void pair(String first,Runnable a,String second,Runnable b){
        LinearLayout box=row();grow(box,pill(first,false,a));space(box,10);grow(box,pill(second,true,b));add(box);
    }
    View glyph(String key,int size,int tint){return new Mark(key,size,tint);}
    View icon(String kind,String label,int size,int tint,int bg,Runnable action){
        View view=glyph(kind,size,tint);click(view,label,bg,48,0,action);return view;
    }
    void hint(String value){TextView t=text(value,14,MID,false);t.setLineSpacing(dp(4),1);add(t);}
    void line(){View v=new View(this);v.setBackgroundColor(0xff242424);body.addView(v,new LinearLayout.LayoutParams(ALL,Math.max(1,dp(.65f))));}
    void section(String value,String link,Runnable action){
        gap(18);LinearLayout r=row();r.setMinimumHeight(dp(44));
        TextView title=title(value,21);title.setAccessibilityHeading(true);grow(r,title);
        if(action!=null){TextView more=text(link,13,GOLD,true);more.setGravity(CENTER);pad(more,7,9);more.setMinimumHeight(dp(44));click(more,link,0,18,0,action);r.addView(more,lp(AUTO,AUTO));}
        add(r);gap(7);
    }
    void option(String kind,String label,String detail,Runnable action){
        LinearLayout t=row();t.setMinimumHeight(dp(69));pad(t,1,11);
        View g=glyph(kind,21,GOLD);g.setBackground(shape(PANEL,14,0));t.addView(g,lp(42,42));space(t,14);
        LinearLayout stack=col();full(stack,text(label,16,FG,true));
        if(detail!=null&&detail.length()>0){space(stack,4);full(stack,text(detail,13,MID,false));}
        grow(t,stack);space(t,8);t.addView(glyph("forward",18,DIM),lp(20,36));
        click(t,label+". "+detail,0,12,0,action);add(t);line();
    }
    EditText input(String value,String hint,int max){
        EditText field=new EditText(this);field.setSingleLine(true);field.setHint(hint);field.setContentDescription(hint);
        field.setTextSize(16);field.setTextColor(FG);field.setHintTextColor(DIM);field.setMinimumHeight(dp(54));
        field.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        field.setTypeface(regular);
        field.setImeOptions(EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING|EditorInfo.IME_FLAG_NO_EXTRACT_UI|EditorInfo.IME_ACTION_DONE);
        field.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        field.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(max)});
        field.setText(value);field.setSelection(field.length());field.setBackground(shape(PANEL,16,LINE));pad(field,15,14);
        return field;
    }
    void hide(){
        if(root!=null&&root.getWindowToken()!=null)getSystemService(InputMethodManager.class).hideSoftInputFromWindow(root.getWindowToken(),0);
    }
    void note(String text){Toast.makeText(this,text,Toast.LENGTH_SHORT).show();}
    void ask(String title,String message,String yes,Runnable action){
        new AlertDialog.Builder(this).setTitle(title).setMessage(message)
            .setNegativeButton("Cancel",null).setPositiveButton(yes,(box,i)->action.run()).show();
    }
    void build(){
        regular=getResources().getFont(art.nu.type.R.font.nu_mono);
        med=Typeface.create(regular,600,false);
        heavy=Typeface.create(regular,Typeface.BOLD);
        Window window=getWindow();window.setBackgroundDrawable(new ColorDrawable(INK));
        window.setStatusBarColor(INK);window.setNavigationBarColor(INK);
        if(Build.VERSION.SDK_INT>=30)window.setDecorFitsSystemWindows(false);
        root=col();root.setBackgroundColor(INK);
        if(Build.VERSION.SDK_INT>=30)root.setOnApplyWindowInsetsListener((v,insets)->{
            android.graphics.Insets a=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
            v.setPadding(a.left,a.top,a.right,a.bottom);return insets;
        });
        bar=row();root.addView(bar,lp(ALL,AUTO));area=new FrameLayout(this);
        root.addView(area,new LinearLayout.LayoutParams(ALL,0,1));mini=col();nav=row();
        full(root,mini);full(root,nav);setContentView(root);
    }
    void canvas(){
        hide();side=Math.max(width()<350?15:20,(width()-700)/2);
        wide=width()>=610&&height()>440;
        bar.removeAllViews();bar.setVisibility(View.VISIBLE);pad(bar,Math.max(9,side-4),5);
        bar.setMinimumHeight(dp(64));bar.setBackgroundColor(INK);
        area.removeAllViews();area.setBackgroundColor(INK);
        scroll=new ScrollView(this);scroll.setFillViewport(true);scroll.setOverScrollMode(View.OVER_SCROLL_IF_CONTENT_SCROLLS);scroll.setVerticalScrollBarEnabled(false);
        body=col();body.setFocusableInTouchMode(true);body.requestFocus();body.setPadding(dp(side),dp(10),dp(side),dp(24));
        scroll.addView(body,new FrameLayout.LayoutParams(ALL,AUTO));area.addView(scroll,new FrameLayout.LayoutParams(ALL,ALL));
    }
    View art(String asset,int pixels,int radius,String fallback){
        if(asset==null||asset.isEmpty()){
            View v=glyph(fallback,Math.max(20,Math.min(pixels,132)/2),GOLD);v.setBackground(shape(ALT,radius,0));return v;
        }
        ImageView image=new ImageView(this){
            final Path mask=new Path();
            @Override public void draw(Canvas c){
                mask.reset();float r=Math.min(dp(radius),Math.min(getWidth(),getHeight())*.5f);
                mask.addRoundRect(0,0,getWidth(),getHeight(),r,r,Path.Direction.CW);
                int depth=c.save();c.clipPath(mask);super.draw(c);c.restoreToCount(depth);
            }
        };
        image.setScaleType(ImageView.ScaleType.CENTER_CROP);
        image.setClipToOutline(true);image.setBackground(shape(PANEL,radius,0));
        image.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        String id=(pixels<110?"s":"l")+asset;
        Bitmap cached=images.get(id);
        if(cached!=null)image.setImageBitmap(cached);
        else{
            image.setTag(id);
            AssetManager assets=getApplicationContext().getAssets();
            ART.execute(()->{
                try{
                    Bitmap bitmap=images.get(id);
                    if(bitmap==null){
                        BitmapFactory.Options opts=new BitmapFactory.Options();opts.inJustDecodeBounds=true;
                        try(InputStream f=assets.open("rv48/"+asset)){BitmapFactory.decodeStream(f,null,opts);}
                        int desired=pixels<110?208:850;
                        opts.inJustDecodeBounds=false;opts.inSampleSize=1;
                        while(opts.outWidth/opts.inSampleSize>desired*2)opts.inSampleSize*=2;
                        try(InputStream f=assets.open("rv48/"+asset)){bitmap=BitmapFactory.decodeStream(f,null,opts);}
                        if(bitmap==null)return;images.put(id,bitmap);
                    }
                    final Bitmap ready=bitmap;
                    ui.post(()->{if(!isDestroyed()&&id.equals(image.getTag()))image.setImageBitmap(ready);});
                }catch(IOException ignored){}
            });
        }
        return image;
    }
    final class Mark extends View {
        String kind;
        int color;
        final int nominal;
        final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
        Mark(String what,int size,int tint){super(OidarUi.this);kind=what;color=tint;nominal=dp(size);setMinimumWidth(nominal);setMinimumHeight(nominal);}
        void line(Canvas c,float x,float y,float a,float b){c.drawLine(x,y,a,b,p);}
        void arc(Canvas c,float radius,float start,float sweep){c.drawArc(12-radius,12-radius,12+radius,12+radius,start,sweep,false,p);}
        void tri(Canvas c,float x,float y,float end,float extent){
            Path q=new Path();q.moveTo(x,y);q.lineTo(end,12);q.lineTo(x,extent);q.close();
            p.setStyle(Paint.Style.FILL_AND_STROKE);c.drawPath(q,p);p.setStyle(Paint.Style.STROKE);
        }
        @Override public void onDraw(Canvas c){
            super.onDraw(c);float size=Math.min(nominal,Math.min(getWidth(),getHeight()));
            c.save();c.translate((getWidth()-size)*.5f,(getHeight()-size)*.5f);c.scale(size/24f,size/24f);
            p.setStrokeWidth(1.75f);p.setStyle(Paint.Style.STROKE);p.setStrokeCap(Paint.Cap.ROUND);p.setStrokeJoin(Paint.Join.ROUND);p.setColor(color);
            switch(kind){
                case "add":line(c,12,4,12,20);line(c,4,12,20,12);break;
                case "back":line(c,15,4,7,12);line(c,7,12,15,20);break;
                case "forward":line(c,9,5,16,12);line(c,16,12,9,19);break;
                case "down":line(c,4,9,12,17);line(c,12,17,20,9);break;
                case "search":c.drawCircle(10,10,7,p);line(c,15.4f,15.4f,21,21);break;
                case "play":tri(c,6.8f,4,19.5f,20);break;
                case "pause":p.setStrokeWidth(4);line(c,8,5.5f,8,18.5f);line(c,16,5.5f,16,18.5f);break;
                case "prev":c.scale(-1,1,12,12);
                case "next":tri(c,5.7f,5.5f,16,18.5f);p.setStrokeWidth(2.6f);line(c,19,5.2f,19,18.8f);break;
                case "stop":p.setStyle(Paint.Style.FILL);c.drawRoundRect(5,5,19,19,3,3,p);break;
                case "close":line(c,6,6,18,18);line(c,18,6,6,18);break;
                case "dots":p.setStyle(Paint.Style.FILL);for(int i=5;i<=19;i+=7)c.drawCircle(i,12,1.65f,p);break;
                case "tv":c.drawRoundRect(2,4,22,17,3,3,p);line(c,8,21,16,21);break;
                case "library":c.drawRoundRect(3,3,7,21,1,1,p);c.drawRoundRect(10,3,14,21,1,1,p);line(c,17,4,21,20);break;
                case "podcast":p.setStyle(Paint.Style.FILL);c.drawCircle(12,10.6f,2.4f,p);
                    c.drawRoundRect(10,14,14,22,2,2,p);p.setStyle(Paint.Style.STROKE);
                    c.drawArc(6.7f,5.3f,17.3f,16,138,264,false,p);c.drawArc(3,1.5f,21,19.5f,135,270,false,p);break;
                case "radio":arc(c,5.8f,132,96);arc(c,5.8f,-48,96);arc(c,10,132,96);arc(c,10,-48,96);
                    p.setStyle(Paint.Style.FILL);c.drawCircle(12,12,2.25f,p);break;
                case "favourite":case "saved":
                    Path love=new Path();love.moveTo(12,20);love.cubicTo(4,14,1,11,3,6.8f);love.cubicTo(5,3,9,3,12,7);
                    love.cubicTo(15,3,19,3,21,6.8f);love.cubicTo(23,11,20,14,12,20);
                    if(kind.equals("saved"))p.setStyle(Paint.Style.FILL);c.drawPath(love,p);break;
                case "queue":for(int i=5;i<21;i+=7){line(c,3,i,4,i);line(c,8,i,21,i);}break;
                case "fullscreen":for(int i=0;i<4;i++){line(c,3,8,3,3);line(c,3,3,8,3);c.rotate(90,12,12);}break;
                case "time":c.drawCircle(12,12,9,p);line(c,12,6,12,12);line(c,12,12,16,15);break;
                case "music":line(c,8,16,8,5);line(c,8,5,20,3);line(c,20,3,20,14);
                    p.setStyle(Paint.Style.FILL);c.drawOval(1,14,8.9f,21,p);c.drawOval(13,12,20.9f,19,p);break;
                case "check":line(c,3,12,9,18);line(c,9,18,21,5);break;
                case "edit":line(c,4,16,16,4);line(c,16,4,20,8);line(c,20,8,8,20);line(c,8,20,3,21);line(c,3,21,4,16);break;
                case "file":c.drawRoundRect(2,6,22,20,3,3,p);line(c,5,3,11,3);line(c,11,3,14,6);break;
                case "logo":p.setStyle(Paint.Style.FILL);c.drawCircle(12,12,11.4f,p);p.setColor(INK);c.drawCircle(12,12,6,p);
                    p.setColor(color);c.drawCircle(12,12,2,p);break;
                default:c.drawCircle(12,12,9.5f,p);arc(c,6,189,81);arc(c,6,9,81);p.setStyle(Paint.Style.FILL);c.drawCircle(12,12,2.6f,p);
            }
            c.restore();
        }
    }
}
