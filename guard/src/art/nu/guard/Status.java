// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import android.content.*;
import android.content.pm.PackageManager;
import android.os.*;
import android.database.Cursor;
import android.net.Uri;
import android.app.job.JobScheduler;

/** One read-only status code for our signed launcher. No paths, timestamps, app names or controls. */
public final class Status extends ContentProvider {
    static final String HOME="art.nu.home";
    static final String PERMISSION="art.nu.guard.permission.STATUS";
    @Override public boolean onCreate(){return true;}
    static int state(Context context,SharedPreferences p,boolean automatic,long now){
        boolean alert=p.getBoolean("pending",false)||p.getBoolean("findings",false);
        boolean feed="Definitions current".equals(Guard.freshness(now,p.getLong("published",0),p.getLong("confirmed",0),
                p.getLong("attempt",0),p.getBoolean("outdated",false)));
        boolean incomplete=p.getBoolean("partial",false)||p.getBoolean("apps-partial",false)||p.contains("apps-start")||
                Engine.coverageExpired(p);
        try{
            int code=art.nu.policy.Rules.evaluate(context,"Protection","alert",alert,"feed_ok",feed,
                "engine_ok",Patches.current(p,now),"automatic",automatic&&p.getBoolean("auto",true)&&p.getBoolean("engine-auto",true),
                "partial",incomplete);
            if(alert)return 3;
            return code;
        }catch(Exception failure){return alert?3:1;}
    }
    @Override public Bundle call(String method,String arg,Bundle extras){
        Context c=getContext();
        if(c==null||!"summary".equals(method)||arg!=null||extras!=null)throw new SecurityException();
        c.enforceCallingPermission(PERMISSION,"Not authorised");
        int uid=Binder.getCallingUid();
        PackageManager pm=c.getPackageManager();
        if(!HOME.equals(getCallingPackage())||pm.checkSignatures(uid,android.os.Process.myUid())!=PackageManager.SIGNATURE_MATCH)
            throw new SecurityException();
        long token=Binder.clearCallingIdentity();
        try{
            JobScheduler scheduler=c.getSystemService(JobScheduler.class);
            boolean planned=scheduler!=null&&scheduler.getPendingJob(Refresh.FEED)!=null&&scheduler.getPendingJob(Refresh.ENGINE)!=null;
            Bundle out=new Bundle();
            out.putInt("state",state(c,c.getSharedPreferences("guard",Context.MODE_PRIVATE),planned,System.currentTimeMillis()));
            return out;
        }finally{Binder.restoreCallingIdentity(token);}
    }
    @Override public String getType(Uri uri){return null;}
    @Override public Cursor query(Uri u,String[] p,String w,String[] a,String order){throw new SecurityException();}
    @Override public Uri insert(Uri u,ContentValues v){throw new SecurityException();}
    @Override public int delete(Uri u,String w,String[] a){throw new SecurityException();}
    @Override public int update(Uri u,ContentValues v,String w,String[] a){throw new SecurityException();}
}
