// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.portal;

import android.content.Context;
import android.content.res.AssetManager;
import android.graphics.Typeface;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.TypefaceSpan;

/** Portal's bundled UI faces. Keep the system fallback for other scripts. */
final class NuType {
    private static NuType loaded;
    final Typeface mono,regular,semibold,bold;

    static synchronized NuType get(Context context){
        if(loaded==null)loaded=new NuType(context.getAssets());
        return loaded;
    }
    private NuType(AssetManager assets){
        mono=face(assets,"NuMono-Regular",400);
        regular=face(assets,"NuRound-Regular",400);
        semibold=face(assets,"NuRound-SemiBold",600);
        bold=face(assets,"NuRound-Bold",700);
    }
    private static Typeface face(AssetManager assets,String name,int weight){
        boolean fixed=name.startsWith("NuMono-");
        try{
            Typeface type=new Typeface.Builder(assets,"fonts/"+name+".ttf")
                .setWeight(weight).setFallback(fixed?"monospace":"sans-serif").build();
            if(type!=null)return type;
        }catch(RuntimeException ignored){
            // A missing font must not prevent the user from booting Linux.
        }
        return Typeface.create(fixed?Typeface.MONOSPACE:Typeface.SANS_SERIF,weight,false);
    }
    CharSequence menuLabel(String text){
        SpannableString title=new SpannableString(text);
        title.setSpan(new TypefaceSpan(mono),0,title.length(),Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        return title;
    }
}
