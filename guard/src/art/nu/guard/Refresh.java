// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import android.app.*;
import android.app.job.*;
import android.os.*;
import android.content.*;
import java.util.concurrent.*;
import java.io.*;
import java.util.*;

public final class Refresh extends JobService {
    static final int FEED=1021,APPS=1022,ENGINE=1023,STARTUP=1024,RETRY=1025;
    static final long HOUR=3600000L;
    static final String CHANNEL="local-alerts";
    final Map<Integer,Engine> active=new HashMap<>();
    static void schedule(Context c){
        JobScheduler j=c.getSystemService(JobScheduler.class);
        if(j==null)return;
        ComponentName service=new ComponentName(c,Refresh.class);
        SharedPreferences p=c.getSharedPreferences("guard",MODE_PRIVATE);
        if(!p.getBoolean("auto",true))j.cancel(FEED);
        else if(j.getPendingJob(FEED)==null){
            j.schedule(new JobInfo.Builder(FEED,service).setPersisted(true)
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(6*HOUR,2*HOUR).build());
        }
        if(!p.getBoolean("engine-auto",true))j.cancel(ENGINE);
        else if(j.getPendingJob(ENGINE)==null){
            j.schedule(new JobInfo.Builder(ENGINE,service).setPersisted(true)
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setRequiresBatteryNotLow(true).setPeriodic(24*HOUR,4*HOUR).build());
        }
        if(!p.getBoolean("engine-auto",true)&&!p.getBoolean("auto",true)){j.cancel(STARTUP);j.cancel(RETRY);}
        if(!p.getBoolean("scheduled",true))j.cancel(APPS);
        else if(j.getPendingJob(APPS)==null){
            j.schedule(new JobInfo.Builder(APPS,service).setPersisted(true)
                .setRequiresBatteryNotLow(true).setRequiresCharging(true)
                .setPeriodic(24*HOUR,8*HOUR).build());
        }
    }
    static void catchUp(Context c){
        JobScheduler j=c.getSystemService(JobScheduler.class);
        if(j==null||j.getPendingJob(STARTUP)!=null)return;
        SharedPreferences p=c.getSharedPreferences("guard",MODE_PRIVATE);
        if(!p.getBoolean("auto",true)&&!p.getBoolean("engine-auto",true))return;
        j.schedule(new JobInfo.Builder(STARTUP,new ComponentName(c,Refresh.class))
            .setMinimumLatency(90000L).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
            .setRequiresBatteryNotLow(true).build());
    }
    // At most one delayed retry. The regular jobs and a due check on
    // foreground start remain configured even if Android drops this one.
    static void retry(Context c){
        JobScheduler j=c.getSystemService(JobScheduler.class);
        if(j==null||j.getPendingJob(RETRY)!=null)return;
        SharedPreferences p=c.getSharedPreferences("guard",MODE_PRIVATE);
        boolean feed=p.getBoolean("auto",true)&&p.getLong("attempt",0)>p.getLong("confirmed",0);
        boolean engine=p.getBoolean("engine-auto",true)&&p.getLong("engine-attempt",0)>p.getLong("engine-ok",0);
        if(!feed&&!engine)return;
        j.schedule(new JobInfo.Builder(RETRY,new ComponentName(c,Refresh.class))
            .setMinimumLatency((engine?4:2)*HOUR).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
            .setRequiresBatteryNotLow(true).setPersisted(true).build());
    }
    static void alerts(Context c){
        NotificationManager m=c.getSystemService(NotificationManager.class);
        if(m==null)return;
        NotificationChannel channel=new NotificationChannel(CHANNEL,"Scan and update warnings",NotificationManager.IMPORTANCE_DEFAULT);
        channel.setLockscreenVisibility(Notification.VISIBILITY_PRIVATE);
        m.createNotificationChannel(channel);
    }
    static void notifyAlert(Context c,String reason,int id){
        NotificationManager m=c.getSystemService(NotificationManager.class);
        if(m==null||!m.areNotificationsEnabled())return;
        alerts(c);
        Intent open=new Intent(c,Guard.class);
        PendingIntent go=PendingIntent.getActivity(c,id,open,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        int icon=c.getResources().getIdentifier("alert","drawable",c.getPackageName());
        Notification note=new Notification.Builder(c,CHANNEL).setContentTitle("nu_ Guard").setContentText(reason)
            .setSmallIcon(icon).setAutoCancel(true).setContentIntent(go).setVisibility(Notification.VISIBILITY_PRIVATE).build();
        try{m.notify(id,note);}catch(SecurityException ignored){}
    }
    static void recordApps(Context c,Engine.Verdict r)throws IOException{
        save(c,r,true);
    }
    static void record(Context c,Engine.Verdict r)throws IOException{
        save(c,r,false);
    }
    // Called on the scanner worker only. Persist one complete outcome before reporting success.
    private static void save(Context c,Engine.Verdict r,boolean apps)throws IOException{
        SharedPreferences store=c.getSharedPreferences("guard",MODE_PRIVATE);
        long now=System.currentTimeMillis();
        SharedPreferences.Editor change=store.edit();
        if(apps)change.putString("apps-result",r.text).putInt("apps-feed",store.getInt("daily",0))
            .putInt("apps-complete",r.complete).putInt("apps-total",r.total)
            .putString("apps-revision",store.getString("revision",Engine.previous(store)))
            .putLong("apps-check",now).putBoolean("apps-partial",r.unreadable>0).remove("apps-start")
            .remove("apps-progress").remove("apps-planned");
        if(r.matches>0)change.putBoolean("pending",true).putString("alert",r.text).putLong("alert-time",now);
        boolean saved=change.putString("last-result",r.text).putLong("last-check",now)
            .putBoolean("findings",r.matches>0).putBoolean("partial",r.unreadable>0).commit();
        if(r.matches>0)notifyAlert(c,"Potential threat detected. Review the local result.",APPS);
        if(!saved)throw new IOException("Unable to save scan results. Check free space and retry.");
    }
    @Override public boolean onStartJob(JobParameters args){
        int id=args.getJobId();
        if((id!=FEED&&id!=APPS&&id!=ENGINE&&id!=STARTUP&&id!=RETRY)||active.containsKey(id))return false;
        Engine engine=new Engine(this);active.put(id,engine);
        Engine.queue.execute(()->{
            try{
                engine.check();
                if(id!=APPS){
                    engine.setup();
                    int mask=engine.due();
                    if(id==FEED)mask=engine.prefs.getBoolean("auto",true)?1:0;
                    if(id==ENGINE)mask=engine.prefs.getBoolean("engine-auto",true)?2:0;
                    long now=System.currentTimeMillis();
                    long sinceFeed=Patches.age(engine.prefs.getLong("attempt",0),now);
                    long sinceEngine=Patches.age(engine.prefs.getLong("engine-attempt",0),now);
                    if(sinceFeed>=0&&sinceFeed<3600)mask&=~1;
                    if(sinceEngine>=0&&sinceEngine<3600)mask&=~2;
                    if(mask!=0){
                        long started=System.currentTimeMillis();
                        engine.prefs.edit().putLong("job-start",started).putInt("job-id",id).putInt("job-channels",mask).apply();
                        engine.maintain(mask);
                        engine.prefs.edit().putLong("job-complete",System.currentTimeMillis()).apply();
                    }
                    if(engine.prefs.getBoolean("outdated",false))notifyAlert(this,"A newer engine is available.",FEED);
                }else {
                    Engine.Verdict r=engine.apps(true,s->{});
                    if(!engine.cancelled){
                        recordApps(this,r);
                        if(r.unreadable>0&&r.matches==0)notifyAlert(this,"Some app files need a longer scan. Open Scan coverage.",APPS);
                    }
                }
            }catch(Exception e){
                if(!engine.cancelled){
                    if(id!=APPS){
                        if(id!=RETRY)retry(this);
                        notifyAlert(this,"Could not confirm updates. Open Guard for details.",id);
                    }
                    else {
                        engine.prefs.edit().putBoolean("apps-partial",true).apply();
                        notifyAlert(this,"Background scan incomplete. Check your apps.",APPS);
                    }
                }
            }finally{
                getMainExecutor().execute(()->{
                    if(active.get(id)==engine){active.remove(id);jobFinished(args,false);}
                });
            }
        });
        return true;
    }
    @Override public boolean onStopJob(JobParameters args){
        Engine e=active.remove(args.getJobId());
        if(e!=null){
            e.cancel();
            if(args.getJobId()==APPS)e.prefs.edit().putBoolean("apps-partial",true).apply();
            else if(args.getJobId()!=RETRY)retry(this);
        }
        return false;
    }
}
