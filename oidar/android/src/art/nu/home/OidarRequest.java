// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.pm.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;

/** A narrow request from the matching signed nu_ Home app. No external
 * media URLs or downloads are accepted here. Only local RV48 entries.
 */
public final class OidarRequest extends Activity {
    final Handler ui=new Handler(Looper.getMainLooper());
    long until,request;
    int attempts;
    boolean closed,selected;
    @Override public void onCreate(Bundle b){
        super.onCreate(b);setResult(RESULT_CANCELED);
        String caller=getCallingPackage();
        if(b!=null||!"art.nu.home".equals(caller)||!"art.nu.oidar.PLAY".equals(getIntent().getAction())||
           getPackageManager().checkSignatures(getPackageName(),caller)!=PackageManager.SIGNATURE_MATCH){
            finish();return;
        }
        String choice=getIntent().getStringExtra("selection");
        if(choice==null||choice.length()>96||!OidarRules.clean(choice,96).equals(choice)){finish();return;}
        TextView label=new TextView(this);label.setText("Oidar\n\nPreparing playback…");
        label.setGravity(Gravity.CENTER);label.setBackgroundColor(Color.BLACK);label.setTextColor(Color.WHITE);
        label.setTypeface(getResources().getFont(art.nu.type.R.font.nu_mono));label.setTextSize(20);setContentView(label);
        until=SystemClock.elapsedRealtime()+20000;
        RecordShelf.FILES.execute(()->{
            try{
                RecordShelf shelf=RecordShelf.read(getApplicationContext());
                ui.post(()->select(shelf,choice));
            }catch(Exception e){ui.post(this::finish);}
        });
    }
    boolean live(){
        KeyguardManager km=getSystemService(KeyguardManager.class);
        return !closed&&!isFinishing()&&!isDestroyed()&&SystemClock.elapsedRealtime()<until&&
            (km==null||!km.isDeviceLocked())&&getSystemService(PowerManager.class).isInteractive();
    }
    static String key(String s){
        return s.toLowerCase(Locale.ROOT).replaceAll("[^\\p{L}\\p{M}\\p{N}]","");
    }
    void select(RecordShelf shelf,String choice){
        if(!live()){finish();return;}
        if(!hasWindowFocus()){
            if(attempts++<60)ui.postDelayed(()->select(shelf,choice),70);else finish();
            return;
        }
        String wanted=key(choice);int station=-1;
        if(!choice.isEmpty()&&wanted.isEmpty()){finish();return;}
        List<Recording> queue=new ArrayList<>();
        if(wanted.isEmpty()){
            // A stable, offline first choice. Never play a private file or
            // restore a web channel on an ambiguous request.
            for(int i=0;i<shelf.stations.size();i++)if(key(shelf.stations.get(i).title).equals("lofi"))station=i;
        }else for(int i=0;i<shelf.stations.size();i++)if(key(shelf.stations.get(i).title).equals(wanted)){
            if(station>=0){finish();return;}station=i;
        }
        if(station>=0)queue=shelf.ready(shelf.stations.get(station).songs);
        else if(!wanted.isEmpty())for(Recording item:shelf.songs)if(shelf.playable(item)&&key(item.title).equals(wanted))queue.add(item);
        if(queue.isEmpty()||station<0&&queue.size()!=1){finish();return;}
        PlayerService.start(this,queue,0,station);
        selected=true;request=PlayerService.sequence;
        ui.postDelayed(this::result,90);
    }
    void result(){
        if(!live()||request!=PlayerService.sequence){finish();return;}
        PlayerService p=PlayerService.current;
        if(p!=null&&PlayerService.pending==null&&p.phase==2&&p.position>0){
            setResult(RESULT_OK);finish();return;
        }
        if(!PlayerService.problem.isEmpty()||p!=null&&p.phase==5){finish();return;}
        ui.postDelayed(this::result,120);
    }
    @Override public void onStop(){super.onStop();if(!isFinishing()){closed=true;finish();}}
    @Override public void onDestroy(){closed=true;ui.removeCallbacksAndMessages(null);super.onDestroy();}
}
