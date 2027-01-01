// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import android.app.Service;
import android.content.Intent;
import android.graphics.*;
import android.graphics.pdf.PdfRenderer;
import android.os.*;
import java.io.*;

/** Native PDF decoding lives outside the UI process with no app permissions.
 * A request conveys just a read-only descriptor, page index and max width. */
public final class Paper extends Service {
    static final int PAGE=IBinder.FIRST_CALL_TRANSACTION;
    static final String DESCRIPTOR="art.nu.files.Paper";
    private final Binder binder=new Binder(){
        @Override protected boolean onTransact(int code,Parcel data,Parcel reply,int flags)throws RemoteException{
            if(code!=PAGE)return super.onTransact(code,data,reply,flags);
            data.enforceInterface(DESCRIPTOR);
            int index=data.readInt(),requested=Math.max(300,Math.min(1400,data.readInt()));
            Bitmap b=null;int pages=0;
            try(ParcelFileDescriptor file=data.readFileDescriptor();
                PdfRenderer pdf=new PdfRenderer(file)){
                pages=pdf.getPageCount();
                if(pages<1||index<0||index>=pages)throw new IOException();
                try(PdfRenderer.Page page=pdf.openPage(index)){
                    int w=page.getWidth(),h=page.getHeight();
                    if(w<1||h<1||w>100000||h>100000)throw new IOException();
                    float scale=Math.min((float)requested/w,2050f/h);
                    b=Bitmap.createBitmap(Math.max(1,Math.round(w*scale)),Math.max(1,Math.round(h*scale)),Bitmap.Config.ARGB_8888);
                    b.eraseColor(Color.WHITE);
                    Matrix m=new Matrix();m.setScale(scale,scale);
                    page.render(b,null,m,PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
                }
            }catch(Exception|OutOfMemoryError problem){
                if(b!=null)b.recycle();
                reply.writeInt(0);return true;
            }
            reply.writeInt(pages);b.writeToParcel(reply,0);b.recycle();
            return true;
        }
    };
    @Override public IBinder onBind(Intent intent){return binder;}
}
