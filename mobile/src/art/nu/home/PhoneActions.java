// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;

import android.app.SearchManager;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.Build;
import android.provider.*;
import android.view.KeyEvent;
import android.media.AudioManager;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;

/** Narrow, foreground-only dispatch interface for direct requests.
 * No general Intent parser and no accessibility, screen or message access.
 * The dry run resolves targets without invoking an Activity or a service.
 */
final class PhoneActions {
    static final int OIDAR_RESULT=4187;
    static final String PLAY="art.nu.oidar.PLAY";
    final Home h;
    final PackageManager pm;
    PhoneActions(Home home){h=home;pm=h.getPackageManager();}
    static final class Target {
        final RoutinePlan.Step step;
        final String detail;
        final boolean ready;
        Intent intent;
        ShortcutInfo shortcut;
        String receiver="",clockSettings="";
        Target(RoutinePlan.Step e,String text,boolean available){step=e;detail=text;ready=available;}
        boolean same(Target other){return ready&&other.ready&&step.line().equals(other.step.line())&&receiver.equals(other.receiver)&&detail.equals(other.detail);}
    }
    static String hex(String key){
        try{
            byte[] data=MessageDigest.getInstance("SHA-256").digest(key.getBytes(StandardCharsets.UTF_8));
            StringBuilder result=new StringBuilder();for(byte b:data)result.append(String.format(Locale.ROOT,"%02x",b&255));
            return result.toString();
        }catch(NoSuchAlgorithmException e){throw new AssertionError();}
    }
    static String shortcutKey(ShortcutInfo info){
        CharSequence value=info.getShortLabel();String label=value==null?"":Library.clean(value);
        if(label.length()>80||label.isEmpty()||label.contains("|"))return "";
        return info.getPackage()+"|"+hex(info.getId())+"|"+label;
    }
    List<ShortcutInfo> shortcuts(String id){
        LauncherApps l=h.getSystemService(LauncherApps.class);
        if(l==null||!l.hasShortcutHostPermission())throw new IllegalArgumentException("Only the selected Android Home app can read app shortcuts.");
        LauncherApps.ShortcutQuery q=new LauncherApps.ShortcutQuery().setPackage(id)
            .setQueryFlags(LauncherApps.ShortcutQuery.FLAG_MATCH_MANIFEST|LauncherApps.ShortcutQuery.FLAG_MATCH_DYNAMIC);
        List<ShortcutInfo> found=l.getShortcuts(q,android.os.Process.myUserHandle());
        List<ShortcutInfo> result=new ArrayList<>();
        if(found!=null)for(ShortcutInfo s:found){
            if(!s.isEnabled()||!s.getPackage().equals(id)||!android.os.Process.myUserHandle().equals(s.getUserHandle())||shortcutKey(s).isEmpty())continue;
            result.add(s);if(result.size()>=48)break;
        }
        return result;
    }
    static String alias(String key){
        switch(key){
            case "oidar":case "radio":case "myradio":case "music":return Home.OIDAR;
            case "monomessenger":case "mono":return Home.MONO;
            case "shamwui":case "nushamwui":case "musicstudio":return Home.SYNTH;
            case "yolkvolt":case "volt":return Home.VOLT;
            case "paradiseglobe":case "globe":return Home.GLOBE;
            case "guard":case "nuguard":return Home.GUARD;
            case "nufiles":case "mediaencoder":return Home.FILES;
            case "nucreate":case "creator":return Home.CREATE;
            case "nuportal":return Home.PORTAL;
            case "firefox":case "securebrowser":return Home.FIREFOX;
            default:return "";
        }
    }
    static Intent external(RoutinePlan.Step step){
        String arg=step.arg;
        switch(step.action.key){
            case "timer":return new Intent(AlarmClock.ACTION_SET_TIMER)
                .putExtra(AlarmClock.EXTRA_LENGTH,Integer.parseInt(arg)).putExtra(AlarmClock.EXTRA_MESSAGE,"auku_")
                .putExtra(AlarmClock.EXTRA_SKIP_UI,true);
            case "alarm":return new Intent(AlarmClock.ACTION_SET_ALARM)
                .putExtra(AlarmClock.EXTRA_HOUR,Integer.parseInt(arg.substring(0,2)))
                .putExtra(AlarmClock.EXTRA_MINUTES,Integer.parseInt(arg.substring(3)))
                .putExtra(AlarmClock.EXTRA_MESSAGE,"auku_").putExtra(AlarmClock.EXTRA_SKIP_UI,true);
            case "dial":return new Intent(Intent.ACTION_DIAL,Uri.fromParts("tel",arg,null));
            case "sms":return new Intent(Intent.ACTION_SENDTO,Uri.parse("smsto:")).putExtra("sms_body",arg);
            case "email":return new Intent(Intent.ACTION_SENDTO,Uri.parse("mailto:")).putExtra(Intent.EXTRA_TEXT,arg);
            case "calendar":return new Intent(Intent.ACTION_INSERT,CalendarContract.Events.CONTENT_URI).putExtra(CalendarContract.Events.TITLE,arg);
            case "maps":return new Intent(Intent.ACTION_VIEW,Uri.parse("geo:0,0?q="+Uri.encode(arg)));
            case "song":return Music.request(arg);
            case "search":return new Intent(Intent.ACTION_WEB_SEARCH).putExtra(SearchManager.QUERY,arg);
            case "share":return new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT,arg);
            case "panel":return new Intent(arg.equals("volume")?(Build.VERSION.SDK_INT>=29?
                Settings.Panel.ACTION_VOLUME:Settings.ACTION_SOUND_SETTINGS):Auku.panel(arg));
            case "oidar":return new Intent(PLAY).setClassName(Home.OIDAR,"art.nu.home.OidarRequest").putExtra("selection",arg);
            default:return null;
        }
    }
    boolean genuine(String id){
        if(!h.genuineTool(id))return false;
        if(Home.GUARD.equals(id))return h.ownGuard();
        if(Arrays.asList(Home.VOLT,Home.SYNTH,Home.GLOBE,Home.OIDAR).contains(id))return h.installedEdition(id);
        return !h.getPackageName().equals(id);
    }
    static boolean alertsEnabled(int sdk,int permission){return sdk<33||permission==PackageManager.PERMISSION_GRANTED;}
    Target resolve(RoutinePlan.Step step,List<Library.Entry> apps){
        try{
            String key=step.action.key,arg=step.arg;
            if(key.equals("open")){
                String term=Command.appKey(arg),pkg=alias(term);
                Library.Entry chosen=null;
                for(Library.Entry e:apps){
                    if(!pkg.isEmpty()?!e.id.equals(pkg):!Command.appKey(e.title).equals(term)&&!arg.equals(e.id))continue;
                    if(chosen!=null)return new Target(step,"Several apps match. Choose one by package in Add step.",false);
                    chosen=e;
                }
                if(chosen==null)return new Target(step,"App unavailable. Pick an installed app.",false);
                if(!genuine(chosen.id))return new Target(step,"Check the signature of this nu_ app.",false);
                Target t=new Target(step,chosen.title+" · "+chosen.id,true);
                t.intent=Intent.makeMainActivity(chosen.component).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
                t.receiver=chosen.component.flattenToString();return t;
            }
            if(key.equals("shortcut")){
                String id=arg.substring(0,arg.indexOf('|'));
                if(genuine(id))for(ShortcutInfo s:shortcuts(id))if(arg.equals(shortcutKey(s))){
                    Target t=new Target(step,"Review and open in "+id,true);t.shortcut=s;t.receiver=id;return t;
                }
                return new Target(step,"Shortcut changed. Choose it again.",false);
            }
            if(key.equals("oidar")&&!genuine(Home.OIDAR))return new Target(step,"Install the matching Oidar edition first.",false);
            Intent intent=external(step);
            if(intent==null){
                boolean local=key.matches("media|news|note|show|time");
                return new Target(step,local?step.action.detail:"Unknown app request",local);
            }
            List<ResolveInfo> matches=pm.queryIntentActivities(intent,PackageManager.MATCH_DEFAULT_ONLY);
            Map<String,ResolveInfo> offered=new TreeMap<>();
            for(ResolveInfo match:matches)if(match.activityInfo!=null&&match.activityInfo.exported){
                ActivityInfo info=match.activityInfo;
                if(info.packageName.equals(h.getPackageName()))continue;
                if(info.permission!=null&&h.checkSelfPermission(info.permission)!=PackageManager.PERMISSION_GRANTED)continue;
                offered.put(new ComponentName(info.packageName,info.name).flattenToString(),match);
            }
            if(offered.isEmpty())return new Target(step,"No compatible app on this device. Replace or remove the step.",false);
            if(step.action.mode.equals("clock")){
                for(ResolveInfo clock:offered.values()){
                    String pkg=clock.activityInfo.packageName;
                    if(!alertsEnabled(Build.VERSION.SDK_INT,pm.checkPermission("android.permission.POST_NOTIFICATIONS",pkg))){
                        if(offered.size()>1)continue;
                        Target disabled=new Target(step,"Clock alerts are off. Tap this step to check notifications.",false);
                        disabled.clockSettings=pkg;return disabled;
                    }
                }
            }
            String desc=step.action.detail;
            boolean pick=key.equals("share")||offered.size()>1;
            if(pick&&step.action.mode.equals("clock"))desc+=" · Check alerts in the chosen Clock app";
            String id=offered.keySet().iterator().next();
            if(!pick){
                intent.setComponent(ComponentName.unflattenFromString(id));
                CharSequence label=offered.get(id).activityInfo.applicationInfo.loadLabel(pm);
                desc+=" · "+Library.clean(label);
            }else{
                desc+=" · Choose an app";
                if(key.equals("timer")||key.equals("alarm"))intent.putExtra(AlarmClock.EXTRA_SKIP_UI,false);
                else intent=Intent.createChooser(intent,"Choose an app");
            }
            Target t=new Target(step,desc,true);t.intent=intent;t.receiver=String.join(",",offered.keySet());return t;
        }catch(Exception e){return new Target(step,"App action unavailable. Check your selected Home and installed apps.",false);}
    }
    List<Target> test(RoutinePlan.Program program){
        boolean needsApps=false;
        for(RoutinePlan.Step step:program.steps)if(step.action.key.equals("open"))needsApps=true;
        List<Library.Entry> apps=needsApps?h.library.launchers():Collections.emptyList();
        List<Target> result=new ArrayList<>();for(RoutinePlan.Step step:program.steps)result.add(resolve(step,apps));
        return result;
    }
    // Called only by the coordinator after revalidation and the foreground gate.
    boolean dispatch(Target target){
        if(!h.auku.voice.unlocked()||!h.hasWindowFocus()||!"routineRun".equals(h.page)||!target.ready)return false;
        try{
            String action=target.step.action.key;
            if(target.shortcut!=null){
                h.getSystemService(LauncherApps.class).startShortcut(target.shortcut,null,null);return true;
            }
            if(action.equals("oidar")){
                h.startActivityForResult(target.intent,OIDAR_RESULT);return true;
            }
            if(action.equals("media")){
                String op=target.step.arg;
                if(Playback.active!=null){Playback.active.command(op);return true;}
                int code=Music.key(op);if(code==0)return false;
                AudioManager audio=h.getSystemService(AudioManager.class);
                long when=android.os.SystemClock.uptimeMillis();
                audio.dispatchMediaKeyEvent(new KeyEvent(when,when,KeyEvent.ACTION_DOWN,code,0));
                audio.dispatchMediaKeyEvent(new KeyEvent(when,android.os.SystemClock.uptimeMillis(),KeyEvent.ACTION_UP,code,0));
                return true;
            }
            return target.intent!=null&&h.start(target.intent);
        }catch(RuntimeException refused){return false;}
    }
}
