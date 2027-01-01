// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import android.content.*;
import android.content.pm.*;
import java.util.*;
import java.io.*;
import java.util.zip.*;
import java.security.*;
import java.nio.charset.StandardCharsets;

/** Read the same PackageManager surface as Guard. No names, paths, samples, cache keys
 * or package identifiers leave the phone. Ignore private app storage. */
final class Triage {
    static List<File> remaining(Engine e,Checks c)throws Exception {
        PackageManager pm=e.app.getPackageManager();
        SharedPreferences p=e.prefs;
        String pre=e.databaseRevision(e.stamp().version);
        long now=System.currentTimeMillis();
        Set<String> seen=new HashSet<>();
        ArrayList<File> files=new ArrayList<>();
        int count=0,current=0,stale=0,errors=0;
        for(ResolveInfo ri:pm.queryIntentActivities(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER),0)){
            ApplicationInfo info=ri.activityInfo.applicationInfo;
            if((info.flags&ApplicationInfo.FLAG_SYSTEM)!=0||!seen.add(info.packageName)||info.packageName.equals(e.app.getPackageName()))continue;
            try{
                long changed=pm.getPackageInfo(info.packageName,0).lastUpdateTime;
                ArrayList<String> group=new ArrayList<>();group.add(info.publicSourceDir);
                if(info.splitPublicSourceDirs!=null)Collections.addAll(group,info.splitPublicSourceDirs);
                for(String path:group){
                    count++;
                    if(path==null){errors++;continue;}
                    File f=new File(path);
                    if(!f.isFile()||!f.canRead()||f.length()<=0||f.length()>Components.MAX_APK){errors++;continue;}
                    String key="apk."+Engine.hex(MessageDigest.getInstance("SHA-256").digest(path.getBytes(StandardCharsets.UTF_8)));
                    String rev=pre+changed+"/"+f.length()+"/"+f.lastModified()+"/";
                    String cached=p.getString(key,"");
                    if(cached.startsWith(rev)){
                        try{
                            long age=now-Long.parseLong(cached.substring(rev.length()));
                            if(age>=0&&age<12*Refresh.HOUR){current++;continue;}
                            stale++;
                        }catch(NumberFormatException ex){}
                    }
                    files.add(f);
                }
            }catch(PackageManager.NameNotFoundException|SecurityException ex){errors++;}
        }
        c.say("Visible "+count+" unchanged recent "+current+" need check "+files.size()+" expired "+stale+" unreadable "+errors);
        c.say("Daily "+e.stamp().version+"  prior partial "+p.getBoolean("apps-partial",false)+"  pending warning "+p.getBoolean("pending",false));
        files.sort(Comparator.comparingLong(File::length));
        return files;
    }
    static void report(Engine e,Checks c)throws Exception {
        List<File> files=remaining(e,c);
        if(files.size()>12){c.say("Set changed substantially. Count only.");return;}
        int item=0;
        for(File f:files){
            item++;
            try(ZipFile zip=new ZipFile(f)){
                long bytes=0,largest=0,stored=0;
                int empty=0,dirs=0,other=0,large=0;
                Set<String> names=new HashSet<>();
                Enumeration<? extends ZipEntry> it=zip.entries();
                while(it.hasMoreElements()){
                    ZipEntry z=it.nextElement();long n=z.getSize();
                    names.add(z.getName());
                    if(z.isDirectory())dirs++;
                    if(n==0)empty++;
                    if(z.getMethod()!=0&&z.getMethod()!=8)other++;
                    if(n>200*Components.M)large++;
                    bytes+=n;largest=Math.max(largest,n);
                    if(z.getMethod()==0)stored+=n;
                }
                c.say("Item "+item+" APK MiB "+f.length()/Components.M+" inflated MiB "+bytes/Components.M+" entries "+zip.size()+" dirs "+dirs+" empty "+empty+" duplicate "+(zip.size()-names.size())+" large "+large+" biggest MiB "+largest/Components.M+" stored MiB "+stored/Components.M+" other "+other);
            }catch(IOException|RuntimeException ex){c.say("Item "+item+" unreadable archive");}
        }
        c.need(true,"Metadata only");
    }
}
