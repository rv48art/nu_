// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;

import android.app.*;
import android.content.*;
import android.content.res.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.os.*;
import android.text.*;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.util.Locale;
import java.util.function.Consumer;
import static android.view.ViewGroup.LayoutParams.*;
import static android.view.Gravity.*;

abstract class Ui extends Activity {
    int bg,fg,accent,sub,line,panel,solid,quiet;
    int side;
    SharedPreferences prefs;
    FrameLayout root;
    ScrollView scroll;
    LinearLayout body;
    int generation;
    String page="";
    Runnable up;
    final Handler main=new Handler(Looper.getMainLooper());
    Typeface regular,med;
    boolean white;
    static final int ALL=MATCH_PARENT,AUTO=WRAP_CONTENT;
    abstract void home();
    void beforePage(){}
    @Override protected void onCreate(Bundle b){
        super.onCreate(b);
        regular=getResources().getFont(art.nu.type.R.font.nu_mono);
        med=Typeface.create(regular,600,false);
        prefs=getSharedPreferences("surface",MODE_PRIVATE);
        root=new FrameLayout(this);
        if(Build.VERSION.SDK_INT>=30)getWindow().setDecorFitsSystemWindows(false);
        else getWindow().getDecorView().setSystemUiVisibility(1280|View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        if(Build.VERSION.SDK_INT>=29){
            getWindow().setNavigationBarContrastEnforced(false);
            getWindow().setStatusBarContrastEnforced(false);
        }
        setContentView(root);
        root.setOnApplyWindowInsetsListener((v,in)->{
            if(Build.VERSION.SDK_INT>=30){
                Insets s=in.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
                v.setPadding(s.left,s.top,s.right,s.bottom);
            }else v.setPadding(in.getSystemWindowInsetLeft(),in.getSystemWindowInsetTop(),
                in.getSystemWindowInsetRight(),in.getSystemWindowInsetBottom());
            return in;
        });
        root.requestApplyInsets();
        colors();
    }
    void colors(){
        white=prefs.getBoolean("paper",false);
        bg=white?Color.WHITE:Color.BLACK;
        solid=white?Color.BLACK:Color.WHITE;
        fg=prefs.getInt(white?"text.day":"text.night",solid);
        accent=prefs.getInt(white?"ui.day":"ui.night",solid);
        sub=Art.blend(bg,fg,.80f);
        line=Art.blend(bg,accent,.19f);
        panel=Art.blend(bg,accent,.075f);
        quiet=Art.blend(bg,accent,.12f);
        root.setBackgroundColor(bg);
        int flags=View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR|View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
        if(Build.VERSION.SDK_INT>=30){
            WindowInsetsController c=getWindow().getInsetsController();
            int mask=WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS|WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            if(c!=null)c.setSystemBarsAppearance(white?mask:0,mask);
        } else {
            View v=getWindow().getDecorView();
            v.setSystemUiVisibility((v.getSystemUiVisibility()&~flags)|(white?flags:0));
        }
    }
    int dp(float d){return Math.round(d*getResources().getDisplayMetrics().density);}
    int width(){return getResources().getConfiguration().screenWidthDp;}
    int height(){return getResources().getConfiguration().screenHeightDp;}
    int len(int x){return x<0?x:dp(x);}
    LinearLayout.LayoutParams lp(int w,int h){return new LinearLayout.LayoutParams(len(w),len(h));}
    LinearLayout.LayoutParams wt(int size,float weight){
        return new LinearLayout.LayoutParams(0,len(size),weight);
    }
    void pad(View v,int l,int t,int r,int b){v.setPaddingRelative(dp(l),dp(t),dp(r),dp(b));}
    void pad(View v,int h,int vgap){pad(v,h,vgap,h,vgap);}
    LinearLayout stack(boolean horiz){
        LinearLayout l=new LinearLayout(this);
        l.setOrientation(horiz?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        l.setGravity(horiz?CENTER_VERTICAL:START);l.setBaselineAligned(false);
        return l;
    }
    LinearLayout row(){return stack(true);}
    LinearLayout col(){return stack(false);}
    void add(LinearLayout l,View v){l.addView(v,lp(ALL,AUTO));}
    void add(View v){add(body,v);}
    void grow(LinearLayout l,View v){l.addView(v,wt(AUTO,1));}
    void spacer(LinearLayout l){grow(l,new Space(this));}
    void space(LinearLayout l,int n){
        if(l.getOrientation()==LinearLayout.HORIZONTAL)l.addView(new Space(this),lp(n,1));
        else l.addView(new Space(this),lp(1,n));
    }
    void gap(int n){space(body,n);}
    void rule(LinearLayout l){
        View v=new View(this);v.setBackgroundColor(line);
        l.addView(v,new LinearLayout.LayoutParams(ALL,Math.max(1,dp(.55f))));
    }
    GradientDrawable shape(int color,int r,int stroke){
        GradientDrawable g=new GradientDrawable();g.setColor(color);g.setCornerRadius(dp(r));
        if(stroke!=0)g.setStroke(Math.max(1,dp(.75f)),stroke);
        return g;
    }
    TextView label(CharSequence text,float sp,int color,boolean bold){
        TextView t=new TextView(this);t.setTextColor(color);t.setTextSize(sp);
        t.setText(text);t.setGravity(START|CENTER_VERTICAL);
        t.setTypeface(bold?med:regular);t.setIncludeFontPadding(false);
        t.setLineSpacing(dp(2),1.01f);
        return t;
    }
    TextView mono(String s,float size,int color){
        return label(s,size,color,false);
    }
    TextView tag(String s){
        TextView t=label(s.toUpperCase(Locale.ROOT),11,sub,true);
        t.setLetterSpacing(.15f);return t;
    }
    void section(String text){gap(22);add(tag(text));gap(8);}
    void hint(String text){TextView t=label(text,14,sub,false);t.setLineSpacing(dp(3),1.05f);add(t);}
    TextView result(String text){
        TextView t=mono(text,14,fg);pad(t,15,14);t.setBackground(shape(panel,16,line));
        t.setTextIsSelectable(true);add(t);return t;
    }
    View glyph(String key,int size,int tint){return new Art.Icon(this,key,tint,size);}
    void button(View v,String a11y,int color,int r,int stroke,Runnable action){
        if(a11y!=null)v.setContentDescription(a11y);
        v.setFocusable(true);
        v.setOnClickListener(it->action.run());
        v.setBackground(new RippleDrawable(ColorStateList.valueOf(Art.alpha(solid,46)),shape(color,r,stroke),shape(Color.WHITE,r,0)));
        v.setAccessibilityDelegate(new View.AccessibilityDelegate(){
            @Override public void onInitializeAccessibilityNodeInfo(View a,android.view.accessibility.AccessibilityNodeInfo i){
                super.onInitializeAccessibilityNodeInfo(a,i);i.setClassName(Button.class.getName());
            }
        });
    }
    View icon(String kind,String description,Runnable run){
        View v=glyph(kind,23,accent);button(v,description,panel,30,0,run);return v;
    }
    TextView pill(String title,boolean strong,Runnable run){
        TextView v=label(title,15,strong?bg:fg,true);
        v.setMinimumHeight(dp(50));v.setGravity(CENTER);pad(v,12,10);
        button(v,title,strong?accent:panel,30,strong?0:line,run);
        return v;
    }
    LinearLayout pair(String a,Runnable ra,String b,Runnable rb){
        LinearLayout box=row();grow(box,pill(a,false,ra));space(box,10);
        grow(box,pill(b,true,rb));add(box);return box;
    }
    LinearLayout tile(String key,String text,String detail,String go,Runnable action){
        LinearLayout l=row();l.setMinimumHeight(dp(64));pad(l,4,10);
        if(key!=null){l.addView(glyph(key,23,accent),lp(28,36));space(l,14);}
        LinearLayout v=col();add(v,label(text,17,fg,true));
        if(detail!=null&&!detail.isEmpty()){
            space(v,4);add(v,label(detail,13,sub,false));
        }
        grow(l,v);space(l,8);
        if(go!=null)l.addView(glyph(go,19,sub),lp(24,36));
        button(l,text+(detail==null?"":". "+detail),Color.TRANSPARENT,14,0,action);
        return l;
    }
    void option(String key,String text,String note,Runnable action){
        add(tile(key,text,note,"Next",action));rule(body);
    }
    EditText field(String value,String hint,boolean multi,int length){
        EditText e=new EditText(this);
        e.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS|(multi?InputType.TYPE_TEXT_FLAG_MULTI_LINE:0));
        e.setSingleLine(!multi);
        e.setTextSize(16);e.setTypeface(regular);
        e.setFilters(new InputFilter[]{new InputFilter.LengthFilter(length)});
        e.setMinimumHeight(dp(52));e.setTextColor(fg);e.setHintTextColor(sub);
        e.setImeOptions(EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING|EditorInfo.IME_FLAG_NO_EXTRACT_UI|(multi?EditorInfo.IME_ACTION_NONE:EditorInfo.IME_ACTION_DONE));
        e.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        e.setGravity(START|(multi?TOP:CENTER_VERTICAL));e.setHint(hint);e.setContentDescription(hint);
        e.setText(value);e.setSelection(e.length());
        e.setBackground(shape(panel,multi?17:28,line));pad(e,17,13);
        return e;
    }
    void edits(EditText t,Consumer<String> job){
        t.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int a,int b,int c){}
            public void onTextChanged(CharSequence s,int a,int b,int c){}
            public void afterTextChanged(Editable s){job.accept(s.toString());}
        });
    }
    void keyboard(EditText e){
        e.requestFocus();e.post(()->{if(e.isAttachedToWindow())getSystemService(InputMethodManager.class).showSoftInput(e,InputMethodManager.SHOW_IMPLICIT);});
    }
    void hide(){
        if(root.getWindowToken()==null)return;
        getSystemService(InputMethodManager.class).hideSoftInputFromWindow(root.getWindowToken(),0);
    }
    void note(String s){Toast.makeText(this,s,Toast.LENGTH_SHORT).show();}
    void screen(String where,Runnable back){
        beforePage();
        if(root.getWindowToken()!=null)hide();
        generation++;up=back;page=where;
        root.removeAllViews();
        side=Math.max(width()<350?17:24,(width()-588)/2);
        scroll=new ScrollView(this);
        scroll.setOverScrollMode(View.OVER_SCROLL_IF_CONTENT_SCROLLS);
        scroll.setVerticalScrollBarEnabled(false);
        scroll.setFillViewport(true);
        body=col();body.setFocusableInTouchMode(true);body.requestFocus();
        pad(body,side,10,side,20);
        scroll.addView(body,new FrameLayout.LayoutParams(ALL,AUTO));
        root.addView(scroll,new FrameLayout.LayoutParams(ALL,ALL));
    }
    void heading(String title,String kind,String action,Runnable run){
        LinearLayout r=row();
        r.addView(icon("Back","Back",this::back),lp(48,48));space(r,14);
        TextView t=label(title,20,fg,true);t.setAccessibilityHeading(true);grow(r,t);
        if(run!=null){space(r,8);r.addView(icon(kind,action,run),lp(48,48));}
        add(r);gap(21);
    }
    void heading(String text){heading(text,"Home","nu_ Home",this::home);}
    void bottom(){
        ScrollView s=scroll;s.post(()->s.scrollTo(0,s.getChildAt(0).getHeight()));
    }
    void back(){
        if(up!=null)up.run();else moveTaskToBack(true);
    }
    @Override public void onBackPressed(){back();}
    int dialogStyle(){return white?art.nu.type.R.style.NuDialogLight:art.nu.type.R.style.NuDialog;}
    void ask(String title,String message,String yes,Runnable action){
        new AlertDialog.Builder(this,dialogStyle())
            .setTitle(title).setMessage(message).setNegativeButton("Cancel",null)
            .setPositiveButton(yes,(box,i)->action.run()).show();
    }
    boolean start(Intent i){
        try{startActivity(i);return true;}
        catch(ActivityNotFoundException|SecurityException denied){return false;}
    }
}
