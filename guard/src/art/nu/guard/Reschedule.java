// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.guard;
import android.content.*;

public final class Reschedule extends BroadcastReceiver {
    @Override public void onReceive(Context c,Intent intent) {
        String action=intent==null?null:intent.getAction();
        if(Intent.ACTION_MY_PACKAGE_REPLACED.equals(action)||Intent.ACTION_BOOT_COMPLETED.equals(action)){
            Refresh.schedule(c);
            Refresh.catchUp(c);
        }
    }
}
