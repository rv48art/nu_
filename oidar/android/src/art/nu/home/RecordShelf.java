// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;

import android.content.*;
import android.content.res.*;
import android.content.pm.*;
import android.database.Cursor;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.*;
import android.provider.OpenableColumns;
import android.system.Os;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import org.json.*;

/** Oidar's private index. Source APKs and packs are only read as media data. */
final class RecordShelf {
    static final ExecutorService FILES=Executors.newSingleThreadExecutor();
    static final ExecutorService CHANNELS=Executors.newFixedThreadPool(2);
    static volatile RecordShelf loaded;
    static final class SetList {
        final String title,cover;
        final List<Recording> songs=new ArrayList<>();
        SetList(String label,String pic){title=label;cover=pic;}
    }
    final Context app;
    final SharedPreferences prefs;
    final OidarRules rules;
    final JSONObject library,edition,links;
    final JSONArray messages;
    final Set<Integer> starter=new HashSet<>();
    final List<Recording> songs=new ArrayList<>();
    final List<SetList> stations=new ArrayList<>(),albums=new ArrayList<>();
    final List<Recording> directory=new ArrayList<>();
    final List<Recording> added=new ArrayList<>();
    final Set<String> starred=new HashSet<>();
    final List<String> recent=new ArrayList<>();
    final long[] lengths=new long[3];
    final byte[][] headers=new byte[3][];
    final String[] sums=new String[3];
    final int[] volumes;
    final long[] offsets,sizes;
    final double[] trims;
    volatile AssetManager companion;
    volatile boolean[] mounted=new boolean[3];
    static synchronized RecordShelf read(Context context)throws Exception{
        if(loaded==null)loaded=new RecordShelf(context.getApplicationContext());
        return loaded;
    }
    String asset(String name)throws IOException{
        return new String(OidarRules.read(app.getAssets().open("rv48/"+name),3000000),StandardCharsets.UTF_8);
    }
    RecordShelf(Context context)throws Exception{
        app=context;prefs=app.getSharedPreferences("oidar-v1",Context.MODE_PRIVATE);
        rules=new OidarRules(OidarRules.read(app.getAssets().open("main.nub"),1048576));
        JSONArray guide=new JSONArray(new String(OidarRules.read(app.getAssets().open("catalogue.json"),65536),StandardCharsets.UTF_8));
        Set<String> seen=new HashSet<>();
        for(int i=0;i<guide.length();i++){
            JSONObject row=guide.getJSONObject(i);
            String link=row.getString("url"),type=row.getString("kind");
            // Only podcasts come from the bundled guide. TV and web radio use saved links.
            if(!type.equals("podcast"))continue;
            if(!OidarRules.valid(link)||!seen.add(link))
                throw new IOException("Invalid built-in source");
            directory.add(new Recording(Recording.FEED,"guide-"+Channels.id(link),
                row.getString("title"),row.getString("by"),link,false,-1,0,""));
        }
        library=new JSONObject(asset("library.json"));edition=new JSONObject(asset("edition.json"));
        links=new JSONObject(asset("links.json"));messages=new JSONArray(asset("spots/index.json"));
        JSONArray demo=library.getJSONArray("demo");
        for(int i=0;i<demo.length();i++)starter.add(demo.getInt(i));
        JSONArray data=library.getJSONArray("tracks"),releases=library.getJSONArray("releases"),channels=library.getJSONArray("stations");
        if(starter.size()!=24||data.length()!=787||releases.length()!=76||channels.length()!=23||messages.length()!=23)throw new IOException("Wrong RV48 catalogue");
        volumes=new int[data.length()];offsets=new long[data.length()];sizes=new long[data.length()];trims=new double[data.length()];
        lengths[0]=edition.getLong("apkBytes");headers[0]=new byte[]{80,75,3,4};sums[0]=edition.getString("apkSha256");
        for(int i=1;i<=2;i++){
            JSONObject pack=library.getJSONArray("volumes").getJSONObject(i-1);
            if(pack.getInt("id")!=i)throw new IOException("Pack number");
            lengths[i]=pack.getLong("bytes");headers[i]=pack.getString("marker").getBytes(StandardCharsets.US_ASCII);
            sums[i]=edition.getJSONArray("packSha256").getString(i-1);
        }
        for(int i=0;i<data.length();i++){
            JSONObject row=data.getJSONObject(i);
            if(row.getInt("id")!=i)throw new IOException("Unknown soundtrack");
            int v=volumes[i]=row.getInt("volume");
            long len=sizes[i]=row.getLong("bytes");
            long at=offsets[i]=v==0?edition.getJSONObject("base").getJSONArray(String.valueOf(i)).getLong(0):row.getLong("at");
            if(at<headers[v].length||len<1||at>lengths[v]-len)throw new IOException("Track range");
            trims[i]=row.optDouble("trim",0);
            String name=row.getString("title");
            String byline=releases.getJSONObject(row.getInt("album")).getString("title");
            songs.add(new Recording(Recording.SONG,"rv"+i,name,byline,"",false,i,
                Math.round(row.getDouble("seconds")),cover(row.getInt("cover"))));
        }
        for(int i=0;i<channels.length();i++){
            JSONObject row=channels.getJSONObject(i);
            SetList section=new SetList(row.getString("name"),"stations/"+i+".webp");
            fill(row,section);stations.add(section);
        }
        for(int i=0;i<releases.length();i++){
            JSONObject row=releases.getJSONObject(i);
            SetList section=new SetList(row.getString("title"),cover(row.getInt("cover")));
            fill(row,section);albums.add(section);
        }
        JSONArray saved=new JSONArray(prefs.getString("sources","[]"));
        for(int i=0;i<saved.length()&&i<200;i++){
            Recording row=Recording.restored(saved.optJSONObject(i));if(row!=null)added.add(row);
        }
        starred.addAll(prefs.getStringSet("stars",Collections.emptySet()));
        for(String id:prefs.getString("recent","").split(" "))if(!id.isEmpty()&&recent.size()<50&&!recent.contains(id))recent.add(id);
        refresh();
    }
    void fill(JSONObject row,SetList list)throws Exception{
        JSONArray ids=row.getJSONArray("records");
        for(int j=0;j<ids.length();j++)list.songs.add(songs.get(ids.getInt(j)));
    }
    static String cover(int number){return String.format(Locale.ROOT,"art/%03d.webp",number);}
    static String song(int number){return String.format(Locale.ROOT,"music/%04d.mp3",number);}
    static String fingerprint(byte[] bytes){
        StringBuilder text=new StringBuilder();for(byte b:bytes)text.append(String.format(Locale.ROOT,"%02x",b&255));return text.toString();
    }
    // Optional offline volumes are local to Oidar. Only the exact catalogue
    // files are recognized. No permission to read the user's downloads.
    final File[] offline=new File[3];
    AssetFileDescriptor offlineFd(int v)throws IOException{
        File file=offline[v];
        if(file==null)throw new IOException("Volume unavailable");
        return new AssetFileDescriptor(ParcelFileDescriptor.open(file,ParcelFileDescriptor.MODE_READ_ONLY),0,file.length());
    }
    boolean cached(int v){
        return offline[v]!=null && !prefs.getBoolean("hidden"+v,false);
    }
    void checkOffline(int v){
        try{
            File folder=app.getExternalFilesDir("RV48");
            if(folder==null)return;
            File file=new File(folder,"volume-"+v+".rv48");
            if(!file.getCanonicalFile().equals(file)||!file.isFile()||file.length()!=lengths[v])return;
            android.system.StructStat st=Os.stat(file.getPath());
            String mark=sums[v]+"-"+st.st_ino+"-"+st.st_ctime+"-"+file.lastModified();
            if(!mark.equals(prefs.getString("validated"+v,""))){
                try(AssetFileDescriptor fd=new AssetFileDescriptor(ParcelFileDescriptor.open(file,ParcelFileDescriptor.MODE_READ_ONLY),0,file.length())){
                    check(fd,v);
                    if(!digest(fd,0,lengths[v]).equals(sums[v]))return;
                }
                prefs.edit().putString("validated"+v,mark).apply();
            }
            offline[v]=file;
        }catch(Exception ignored){}
    }
    void refresh(){
        AssetManager bank=null;
        try{
            PackageManager pm=app.getPackageManager();
            PackageInfo installed=pm.getPackageInfo(edition.getString("id"),0);
            if(installed.getLongVersionCode()==edition.getLong("versionCode")){
                AssetManager other=pm.getResourcesForApplication(installed.applicationInfo).getAssets();
                byte[] manifest=OidarRules.read(other.open("library.json"),1100000);
                if(Arrays.equals(manifest,asset("library.json").getBytes(StandardCharsets.UTF_8)))bank=other;
            }
        }catch(Exception ignored){}
        companion=bank;
        boolean[] state=new boolean[3];
        for(int i=0;i<3;i++){
            String saved=prefs.getString("pack"+i,null);
            offline[i]=null;
            if(i!=0||bank==null)checkOffline(i);
            if(saved==null)continue;
            try(AssetFileDescriptor fd=open(Uri.parse(saved))){check(fd,i);state[i]=true;}catch(Exception ignored){}
        }
        mounted=state;
    }
    boolean playable(Recording r){
        if(r.kind!=Recording.SONG)return true;
        int n=r.index,v=volumes[n];return starter.contains(n)||mounted[v]||cached(v)||v==0&&companion!=null;
    }
    String missing(Recording r){
        int v=volumes[r.index];return v==0?"RV48 Radio 1.2.3":"SoundCloud "+(v+1);
    }
    List<Recording> ready(List<Recording> all){
        List<Recording> rows=new ArrayList<>();for(Recording r:all)if(playable(r)&&!r.collection())rows.add(r);return rows;
    }
    Recording ident(int station,int n){
        try{
            JSONObject row=messages.getJSONArray(station).getJSONObject(n);
            return new Recording(Recording.BREAK,"spot"+station+"-"+n,stations.get(station).title,
                "RV48 Radio  ·  Station break","spots/"+station+"-"+n+".mp3",false,-1,
                Math.round(row.getDouble("seconds")),stations.get(station).cover);
        }catch(Exception ignored){return null;}
    }
    void store()throws Exception{
        JSONArray list=new JSONArray();
        for(Recording row:added)list.put(row.json());
        prefs.edit().putString("sources",list.toString()).putStringSet("stars",new HashSet<>(starred))
            .putString("recent",String.join(" ",recent)).apply();
    }
    void listened(Recording entry){
        if(entry.kind==Recording.BREAK||entry.kind==Recording.EPISODE)return;
        recent.remove(entry.key);recent.add(0,entry.key);
        while(recent.size()>50)recent.remove(recent.size()-1);
        prefs.edit().putString("recent",String.join(" ",recent)).apply();
    }
    void star(Recording row){
        if(!starred.add(row.key))starred.remove(row.key);
        prefs.edit().putStringSet("stars",new HashSet<>(starred)).apply();
    }
    Recording same(String address){
        for(Recording row:added)if(row.url.equals(address))return row;
        return null;
    }
    boolean add(Recording row,Recording replace)throws Exception{
        Recording dupe=same(row.url);
        if(dupe!=null&&dupe!=replace)return false;
        int old=added.indexOf(replace);
        if(old<0&&added.size()>=200)return false;
        if(old<0)added.add(0,row);else added.set(old,row);
        store();return true;
    }
    void remove(Recording row)throws Exception{
        if(!added.remove(row))return;
        starred.remove(row.key);recent.remove(row.key);store();
        prefs.edit().remove("resume."+row.key).apply();
        if(row.local())release(row.url);
    }
    void release(String address){
        if(address==null||same(address)!=null)return;
        for(int i=0;i<3;i++)if(address.equals(prefs.getString("pack"+i,null)))return;
        try{app.getContentResolver().releasePersistableUriPermission(Uri.parse(address),Intent.FLAG_GRANT_READ_URI_PERMISSION);}catch(Exception ignored){}
    }
    List<Recording> byKeys(Collection<String> ids){
        Map<String,Recording> all=new HashMap<>();
        for(Recording row:added)all.put(row.key,row);for(Recording row:songs)all.put(row.key,row);
        List<Recording> group=new ArrayList<>();for(String key:ids)if(all.containsKey(key))group.add(all.get(key));
        return group;
    }
    Recording picked(Uri uri)throws Exception{
        if(!"content".equals(uri.getScheme())||uri.toString().length()>4096)throw new IOException();
        String name=null,mime=app.getContentResolver().getType(uri);
        try(Cursor c=app.getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){
            if(c!=null&&c.moveToFirst())name=c.getString(0);
        }
        if(mime==null||!mime.startsWith("video/")&&!mime.startsWith("audio/"))throw new IOException();
        boolean video=mime.startsWith("video/");
        if(name==null||name.trim().isEmpty())name=video?"Video":"Audio";
        app.getContentResolver().takePersistableUriPermission(uri,Intent.FLAG_GRANT_READ_URI_PERMISSION);
        return Recording.local(name,uri.toString(),video);
    }
    AssetFileDescriptor open(Uri uri)throws IOException{
        if(!"content".equals(uri.getScheme()))throw new IOException();
        AssetFileDescriptor fd=app.getContentResolver().openAssetFileDescriptor(uri,"r");
        if(fd==null)throw new IOException();return fd;
    }
    void check(AssetFileDescriptor fd,int v)throws Exception{
        if(fd.getLength()!=lengths[v])throw new IOException("Unexpected size");
        byte[] head=new byte[headers[v].length];
        if(Os.pread(fd.getFileDescriptor(),head,0,head.length,fd.getStartOffset())!=head.length||!Arrays.equals(head,headers[v]))
            throw new IOException("Unexpected volume");
    }
    String digest(AssetFileDescriptor fd,long at,long len)throws Exception{
        MessageDigest sha=MessageDigest.getInstance("SHA-256");
        byte[] block=new byte[131072];long read=0;
        while(read<len){
            if(Thread.currentThread().isInterrupted())throw new InterruptedIOException();
            int got=Os.pread(fd.getFileDescriptor(),block,0,(int)Math.min(block.length,len-read),fd.getStartOffset()+at+read);
            if(got<1)throw new IOException();
            sha.update(block,0,got);read+=got;
        }
        return fingerprint(sha.digest());
    }
    void mount(int v,Uri uri)throws Exception{
        if(v<0||v>2||!"content".equals(uri.getScheme()))throw new IOException();
        try(AssetFileDescriptor fd=open(uri)){
            check(fd,v);
            if(!digest(fd,0,lengths[v]).equals(sums[v]))throw new IOException("Unrecognized library");
        }
        app.getContentResolver().takePersistableUriPermission(uri,Intent.FLAG_GRANT_READ_URI_PERMISSION);
        String old=prefs.getString("pack"+v,null);
        prefs.edit().putString("pack"+v,uri.toString()).apply();
        boolean[] update=mounted.clone();update[v]=true;mounted=update;
        if(!uri.toString().equals(old))release(old);
    }
    void detach(int v){
        String old=prefs.getString("pack"+v,null);prefs.edit().remove("pack"+v).apply();
        boolean[] update=mounted.clone();update[v]=false;mounted=update;release(old);
    }
    void source(MediaPlayer player,Recording row)throws Exception{
        if(row.kind==Recording.BREAK){
            if(!row.url.matches("spots/[0-9]+-[0-9]+\\.mp3"))throw new IOException();
            try(AssetFileDescriptor fd=app.getAssets().openFd("rv48/"+row.url)){player.setDataSource(fd);}
            return;
        }
        if(row.kind==Recording.SONG){
            int id=row.index,v=volumes[id];
            if(starter.contains(id)){
                try(AssetFileDescriptor fd=app.getAssets().openFd("rv48/"+song(id))){player.setDataSource(fd);}
                return;
            }
            String saved=prefs.getString("pack"+v,null);
            if(mounted[v]&&saved!=null){
                try(AssetFileDescriptor fd=open(Uri.parse(saved))){
                    check(fd,v);
                    if(v==0&&!digest(fd,offsets[id],sizes[id]).equals(edition.getJSONObject("base").getJSONArray(String.valueOf(id)).getString(2)))throw new IOException();
                    player.setDataSource(fd.getFileDescriptor(),fd.getStartOffset()+offsets[id],sizes[id]);
                }
                return;
            }
            if(cached(v)){
                try(AssetFileDescriptor fd=offlineFd(v)){
                    check(fd,v);
                    player.setDataSource(fd.getFileDescriptor(),offsets[id],sizes[id]);
                }
                return;
            }
            AssetManager bank=companion;
            if(v!=0||bank==null)throw new IOException("Library unavailable");
            try(AssetFileDescriptor fd=bank.openFd(song(id))){
                if(fd.getLength()!=sizes[id]||!digest(fd,0,sizes[id]).equals(edition.getJSONObject("base").getJSONArray(String.valueOf(id)).getString(2)))throw new IOException();
                player.setDataSource(fd);
            }
            return;
        }
        if(row.local()){
            try(AssetFileDescriptor fd=open(Uri.parse(row.url))){player.setDataSource(fd);}return;
        }
        if(row.collection()||!OidarRules.valid(row.url))throw new IOException();
        Channels.publicName(OidarRules.domain(row.url));player.setDataSource(row.url);
    }
}
