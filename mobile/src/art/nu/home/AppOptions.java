// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;

import android.app.Dialog;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.*;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.net.Uri;
import android.os.UserManager;
import android.provider.Settings;
import android.text.TextUtils;
import android.view.*;
import android.widget.*;
import java.util.*;

/** One launcher menu for installed apps. Commands come from the packaged nu_ program.
 * Use only a launcher component selected by the user. Package operations are delegated
 * to Android, never an assistant command or an intent supplied by another application.
 */
final class AppOptions {
    private final Home h;
    private final Map<Integer,List<Object>> cache=new HashMap<>();
    Dialog dialog;
    private ComponentName opened;

    AppOptions(Home home){h=home;}

    List<Object> rows(boolean removable,boolean system,boolean pinned,boolean room){
        removable=removable&&!system;
        int key=(removable?8:0)|(system?4:0)|(pinned?2:0)|(room?1:0);
        if(cache.containsKey(key))return cache.get(key);
        try{
            Nu vm=new Nu(h.getAssets().open("tokens.txt"));
            String program=Home.read(h.getAssets().open("AppOptions.nu"),3072);
            Map<String,String> facts=new HashMap<>();
            facts.put("removable",removable?"1":"0");
            facts.put("built_in",system?"1":"0");
            facts.put("pinned",pinned?"1":"0");
            facts.put("room",room?"1":"0");
            List<Object> result=Collections.unmodifiableList(vm.run(vm.compile(program,facts)));
            Nu.valid(result.size()==12&&"info".equals(result.get(11)),"App menu");
            for(Object part:result)Nu.valid(part instanceof String,"App option");
            cache.put(key,result);
            return result;
        }catch(Exception invalid){throw new IllegalStateException("App menu unavailable");}
    }

    void close(){
        Dialog d=dialog;
        dialog=null;
        if(d!=null&&d.isShowing())d.dismiss();
    }

    private Shelves saved(){
        return new Shelves(h.auku.packageProgram("Pages"),h.prefs.getString(Pages.KEY,""));
    }
    private static boolean builtIn(ApplicationInfo a){
        return (a.flags&(ApplicationInfo.FLAG_SYSTEM|ApplicationInfo.FLAG_UPDATED_SYSTEM_APP))!=0;
    }
    private boolean removable(ApplicationInfo a){
        if(builtIn(a)||h.getPackageName().equals(a.packageName))return false;
        UserManager mgr=h.getSystemService(UserManager.class);
        return mgr!=null&&!mgr.hasUserRestriction(UserManager.DISALLOW_UNINSTALL_APPS);
    }
    private Library.Entry current(ComponentName exact,String id){
        if(id==null||id.equals(h.getPackageName()))return null;
        Intent launch=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER).setPackage(id);
        for(ResolveInfo r:h.library.pm.queryIntentActivities(launch,0)){
            ActivityInfo info=r.activityInfo;
            if(info==null||!id.equals(info.packageName)||!info.exported||!info.enabled||
                info.applicationInfo==null||!info.applicationInfo.enabled||
                !id.equals(info.applicationInfo.packageName))continue;
            if(exact!=null&&!exact.equals(new ComponentName(info.packageName,info.name)))continue;
            return new Library.Entry(r,h.library.pm);
        }
        return null;
    }
    void bind(View v,String id){
        if(id==null)return;
        v.setOnLongClickListener(view->{
            try{
                Intent target=h.library.pm.getLaunchIntentForPackage(id);
                Library.Entry found=target==null?null:current(target.getComponent(),id);
                if(found==null)h.note("This app is unavailable.");
                else show(found);
            }catch(RuntimeException missing){unavailable();}
            return true;
        });
    }
    private void unavailable(){close();h.note("Open All apps to refresh this shortcut.");}
    void show(Library.Entry requested){
        if(h.isFinishing()||h.isDestroyed()||h.paused)return;
        close();
        h.hide();
        try{
            Library.Entry entry=current(requested.component,requested.id);
            if(entry==null){unavailable();return;}
            ApplicationInfo app=entry.info.activityInfo.applicationInfo;
            Shelves local=saved();
            String key=entry.component.flattenToString();
            List<Object> plan=rows(removable(app),builtIn(app),local.home.contains(key),local.home.size()<local.limit);
            Dialog d=new Dialog(h,h.dialogStyle());
            dialog=d;
            d.requestWindowFeature(Window.FEATURE_NO_TITLE);
            d.setCanceledOnTouchOutside(true);
            d.setOnDismissListener(ignored->{if(dialog==d)dialog=null;});
            ScrollView scroll=new ScrollView(h);
            scroll.setVerticalScrollBarEnabled(false);
            scroll.setOverScrollMode(View.OVER_SCROLL_IF_CONTENT_SCROLLS);
            LinearLayout sheet=h.col();
            sheet.setAccessibilityPaneTitle("App options");
            h.pad(sheet,16,12,16,12);
            scroll.addView(sheet,new FrameLayout.LayoutParams(Home.ALL,Home.AUTO));
            LinearLayout head=h.row();
            h.pad(head,6,6,0,12);
            ImageView image=new ImageView(h);
            image.setScaleType(ImageView.ScaleType.FIT_CENTER);
            h.library.load(image,entry,h.generation);
            head.addView(image,h.lp(44,44));h.space(head,14);
            TextView title=h.label(entry.title,18,h.fg,true);
            title.setMaxLines(2);title.setEllipsize(TextUtils.TruncateAt.END);
            title.setAccessibilityHeading(true);
            h.grow(head,title);h.space(head,6);
            View more=h.icon("More","Organise shortcut",()->{if(dialog==d){close();organise(entry);}});
            head.addView(more,h.lp(48,48));
            h.add(sheet,head);h.rule(sheet);h.space(sheet,6);
            for(int i=0;i<plan.size();i+=4){
                String icon=(String)plan.get(i),name=(String)plan.get(i+1),note=(String)plan.get(i+2),cmd=(String)plan.get(i+3);
                boolean locked="locked".equals(cmd);
                LinearLayout row=h.tile(icon,name,note,locked?null:"Next",()->{
                    if(dialog!=d||!d.isShowing())return;
                    close();select(entry,cmd);
                });
                h.pad(row,8,12);
                row.setFilterTouchesWhenObscured(true);
                if(locked){
                    row.setOnClickListener(null);row.setClickable(false);
                    row.setEnabled(false);row.setAlpha(.68f);
                }
                h.add(sheet,row);
            }
            d.setContentView(scroll);
            Window win=d.getWindow();
            win.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            win.setTitle("App options");
            win.setDimAmount(.60f);
            win.setGravity(Gravity.BOTTOM|Gravity.CENTER_HORIZONTAL);
            scroll.setBackground(h.shape(h.panel,26,h.line));
            scroll.setClipToOutline(true);
            d.show();
            WindowManager.LayoutParams attr=win.getAttributes();
            attr.width=h.dp(Math.min(430,Math.max(160,h.width()-28)));
            attr.height=Home.AUTO;
            attr.y=h.dp(h.height()<450?6:14);
            win.setAttributes(attr);
        }catch(RuntimeException error){unavailable();}
    }

    void organise(Library.Entry e){
        String key=e.component.flattenToString();
        Pages p=h.pages;
        if("home".equals(h.page)&&p.layout!=null&&p.layout.home.contains(key)&&p.index==0){
            p.homeShortcut(key);return;
        }
        if(("home".equals(h.page)||"folder".equals(h.page))&&p.layout!=null&&p.icons.containsKey(key)){
            p.move(key);return;
        }
        h.library.organise(e);
    }

    private void select(Library.Entry before,String cmd){
        try{
            Library.Entry e=current(before.component,before.id);
            if(e==null||before.info.activityInfo.applicationInfo.uid!=e.info.activityInfo.applicationInfo.uid){
                unavailable();return;
            }
            String key=e.component.flattenToString();
            switch(cmd){
                case "info":system(e,false);return;
                case "confirm":
                    if(!removable(e.info.activityInfo.applicationInfo)){unavailable();return;}
                    system(e,true);return;
                case "pin":case "unpin":case "arrange":
                    Shelves now=saved();
                    if("arrange".equals(cmd)||("pin".equals(cmd)&&!now.home.contains(key)&&now.home.size()>=now.limit)){
                        h.pages.homeEditor();return;
                    }
                    if("pin".equals(cmd)){
                        now.origin.put(key,"more");
                        now.pin(key);
                    }else now.home.remove(key);
                    h.prefs.edit().putString(Pages.KEY,now.save()).apply();
                    h.home();return;
                default:unavailable();
            }
        }catch(RuntimeException changed){unavailable();}
    }

    // Limit both implicit intents to the platform's installed user interfaces.
    Intent systemIntent(String id,boolean deletion){
        Intent intent=new Intent(deletion?Intent.ACTION_DELETE:Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
            Uri.fromParts("package",id,null));
        ResolveInfo r=h.library.pm.resolveActivity(intent,PackageManager.MATCH_DEFAULT_ONLY|PackageManager.MATCH_SYSTEM_ONLY);
        if(r==null||r.activityInfo==null||!r.activityInfo.exported||!builtIn(r.activityInfo.applicationInfo))return null;
        intent.setComponent(new ComponentName(r.activityInfo.packageName,r.activityInfo.name));
        return intent;
    }
    private void system(Library.Entry e,boolean deletion){
        Intent intent=systemIntent(e.id,deletion);
        if(intent!=null){
            opened=e.component;
            if(h.start(intent))return;
            opened=null;
        }
        h.note(deletion?"Android cannot uninstall this app.":"App information is unavailable.");
    }

    void returned(){
        ComponentName component=opened;
        opened=null;
        if(component==null)return;
        h.library.icons.remove(component.flattenToString());
        if("apps".equals(h.page)||"games".equals(h.page)){
            Library l=h.library;
            l.open(l.games,l.term,l.projects);
        }else if("folder".equals(h.page))h.home();
    }
}
