// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import android.content.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.concurrent.atomic.*;

/** Page through an ordinary document or the verified contents of a nu_ file. */
final class Reader implements ServiceConnection,AutoCloseable {
    final Files a;
    final File file;
    final String ext;
    final TextView label,back,forward,reveal;
    final LinearLayout holder;
    final boolean pdf;
    volatile boolean stopped;
    volatile boolean rendering;
    int page,pages=1;
    volatile IBinder binder;
    boolean bound,expanded;
    Read reader;
    View display;
    Bitmap image;
    Reader(Files activity,File source,String suffix){
        a=activity;file=source;ext=suffix;pdf=ext.equals("pdf");
        holder=new LinearLayout(a);holder.setOrientation(LinearLayout.VERTICAL);
        label=a.text("Preparing preview",12,Files.DIM,false);
        a.add(label);a.gap(10);a.add(holder);a.gap(10);
        LinearLayout row=a.row();
        back=a.button("‹ Prev",false,()->show(page-1));
        forward=a.button("Next ›",false,()->show(page+1));
        reveal=a.button("Expand",false,()->{expanded=!expanded;refresh();});
        row.addView(back,a.flex());row.addView(new Space(a),a.lp(8,1));
        row.addView(reveal,a.flex());row.addView(new Space(a),a.lp(8,1));row.addView(forward,a.flex());
        a.add(row);a.gap(16);enabled(false);
    }
    void enabled(boolean ready){
        back.setEnabled(ready&&page>0);forward.setEnabled(ready&&page<pages-1);reveal.setEnabled(ready);
        for(TextView t:new TextView[]{back,forward,reveal})t.setAlpha(t.isEnabled()?1f:.38f);
    }
    void open(){
        if(pdf){
            try{
                Intent i=new Intent(a,Paper.class);
                bound=a.bindService(i,this,Context.BIND_AUTO_CREATE);
                if(bound)return;
            }catch(RuntimeException ignored){}
            fallback();
        }else show(0);
    }
    void fallback(){
        if(stopped)return;
        label.setText("Page unavailable. You can still save the file.");
        enabled(false);rendering=false;
    }
    public void onServiceConnected(ComponentName n,IBinder service){if(stopped)return;binder=service;show(0);}
    public void onServiceDisconnected(ComponentName n){binder=null;fallback();}
    public void onBindingDied(ComponentName n){binder=null;fallback();}
    void render(int index,int width)throws Exception{
        Parcel request=Parcel.obtain(),response=Parcel.obtain();
        try(ParcelFileDescriptor fileHandle=ParcelFileDescriptor.open(file,ParcelFileDescriptor.MODE_READ_ONLY)){
            request.writeInterfaceToken(Paper.DESCRIPTOR);
            request.writeInt(index);request.writeInt(width);
            request.writeFileDescriptor(fileHandle.getFileDescriptor());
            IBinder b=binder;
            if(b==null||!b.transact(Paper.PAGE,request,response,0))throw new IOException();
            int total=response.readInt();
            if(total<1||total>1000000||index>=total)throw new IOException();
            Bitmap result=Bitmap.CREATOR.createFromParcel(response);
            if(result.getWidth()>1400||result.getHeight()>2050)throw new IOException();
            a.runOnUiThread(()->{
                if(stopped){result.recycle();return;}
                image=result;pages=total;page=index;rendering=false;
                ImageView img=new ImageView(a);
                img.setImageBitmap(result);img.setAdjustViewBounds(true);
                img.setScaleType(ImageView.ScaleType.FIT_CENTER);img.setContentDescription("PDF page "+(index+1));
                display=img;refresh();
            });
        }finally{request.recycle();response.recycle();}
    }
    void show(int index){
        if(stopped||rendering||index<0||index>=pages)return;
        enabled(false);rendering=true;
        label.setText("Reading page "+(index+1));
        int width=Math.max(840,Math.min(1400,a.getResources().getDisplayMetrics().widthPixels));
        a.queue.execute(()->{
            try{
                if(pdf){render(index,width);return;}
                Read doc=reader==null?Read.open(file,ext):reader;
                int total=doc.binary?(int)Math.max(1,(file.length()+511)/512):doc.pages();
                String contents=doc.binary?Read.hex(file,index):doc.page(index);
                a.runOnUiThread(()->{
                    if(stopped)return;
                    reader=doc;page=index;pages=total;rendering=false;
                    TextView t=a.text(contents.isEmpty()?"Empty file":contents,doc.binary?11:13,Files.INK,false);
                    t.setPadding(a.dp(12),a.dp(12),a.dp(12),a.dp(12));
                    t.setTextIsSelectable(true);t.setLineSpacing(a.dp(4),1.02f);
                    display=t;refresh();
                });
            }catch(Exception|OutOfMemoryError problem){a.runOnUiThread(this::fallback);}
        });
    }
    void refresh(){
        if(display==null||stopped)return;
        label.setText((pdf?"PDF":reader.type)+"  ·  "+(page+1)+" / "+pages);
        holder.removeAllViews();
        if(display.getParent() instanceof ViewGroup)((ViewGroup)display.getParent()).removeView(display);
        if(pdf){
            if(expanded){
                HorizontalScrollView wide=new HorizontalScrollView(a);
                int width=Math.max(a.dp(555),image.getWidth());
                wide.addView(display,new FrameLayout.LayoutParams(width,Math.max(1,(int)Math.min(a.dp(1650),(long)width*image.getHeight()/image.getWidth()))));
                holder.addView(wide,a.lp(-1,-2));
            }else holder.addView(display,a.lp(-1,270));
        }else{
            TextView t=(TextView)display;t.setBackground(a.bg(0xff141414,0,10));
            t.setMaxLines(expanded?Integer.MAX_VALUE:9);
            holder.addView(t,a.lp(-1,-2));
        }
        reveal.setText(expanded?"Less":"Expand");
        enabled(true);
    }
    public void close(){
        stopped=true;
        if(bound){a.unbindService(this);bound=false;}
        binder=null;image=null;display=null;reader=null;
    }
}
