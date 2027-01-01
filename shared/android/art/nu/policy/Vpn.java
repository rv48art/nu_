// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.policy;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.provider.Settings;


/** A read-only view of the calling UID's default route. No address or server is queried. */
public final class Vpn {
    private Vpn(){}
    public static final String CLIENT="com.wireguard.android";
    public static final String IDENTITY="84a13fa2c4e0064b0c11654b8a86574b7a9b9352a3834cee32455b061c3d4127";
    private static final String[] TITLE={"Status unavailable","Offline","No VPN detected","VPN · Internet unconfirmed","VPN · Internet available"};
    public static String title(int state){return state>=0&&state<TITLE.length?TITLE[state]:TITLE[0];}
    public static int classify(Context c,boolean known,boolean network,boolean vpn,boolean validated){
        try{return Rules.evaluate(c,"Vpn","observed",known,"network",network,"vpn",vpn,"validated",validated);}
        catch(Exception unavailable){return 0;}
    }
    public static int read(Context c){
        try{
            ConnectivityManager cm=c.getSystemService(ConnectivityManager.class);
            if(cm==null)return 0;
            Network n=cm.getActiveNetwork();
            if(n==null)return classify(c,true,false,false,false);
            NetworkCapabilities a=cm.getNetworkCapabilities(n);
            if(a==null||!n.equals(cm.getActiveNetwork()))return 0;
            boolean reported=a.hasTransport(NetworkCapabilities.TRANSPORT_VPN);
            if(reported==a.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN))return 0;
            return classify(c,true,true,reported,a.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
                &&a.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET));
        }catch(RuntimeException denied){return 0;}
    }
    public static Intent client(Context c){
        try{
            byte[] fingerprint=new byte[32];
            for(int i=0;i<32;i++)fingerprint[i]=(byte)Integer.parseInt(IDENTITY.substring(i*2,i*2+2),16);
            PackageManager pm=c.getPackageManager();
            if(!pm.hasSigningCertificate(CLIENT,fingerprint,PackageManager.CERT_INPUT_SHA256))return null;
            Intent open=pm.getLaunchIntentForPackage(CLIENT);
            if(open==null||open.getComponent()==null||!CLIENT.equals(open.getComponent().getPackageName()))return null;
            return open.setPackage(CLIENT);
        }catch(RuntimeException denied){return null;}
    }
    public static Intent settings(Context c){
        Intent i=new Intent(Settings.ACTION_VPN_SETTINGS);
        try{
            ResolveInfo r=c.getPackageManager().resolveActivity(i,PackageManager.MATCH_SYSTEM_ONLY|PackageManager.MATCH_DEFAULT_ONLY);
            if(r!=null&&r.activityInfo!=null&&r.activityInfo.exported)
                return i.setClassName(r.activityInfo.packageName,r.activityInfo.name);
        }catch(RuntimeException ignored){}
        return null;
    }
}
