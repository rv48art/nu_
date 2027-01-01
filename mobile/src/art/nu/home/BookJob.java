// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.content.*;
import android.net.Uri;
import android.os.*;
import java.io.*;
import java.util.concurrent.*;

/** One temporary private copy, unlinked as soon as the read handle is open.
 * No document URI, permission token or file name is retained. */
final class BookJob implements ServiceConnection {
    final Context app;
    final CancellationSignal signal=new CancellationSignal();
    final CompletableFuture<IBinder> ready=new CompletableFuture<>();
    volatile ParcelFileDescriptor reader;
    volatile InputStream source;
    volatile boolean cancelled;
    BookJob(Context c){app=c.getApplicationContext();}
    @Override public void onServiceConnected(ComponentName name,IBinder service){ready.complete(service);}
    @Override public void onServiceDisconnected(ComponentName name){broken();}
    @Override public void onBindingDied(ComponentName name){broken();}
    @Override public void onNullBinding(ComponentName name){broken();}
    void broken(){ready.completeExceptionally(new IOException("Reader stopped."));}
    void cancel(){
        cancelled=true;broken();signal.cancel();
        BookService.close(reader);BookService.close(source);
    }
    void check()throws IOException{if(cancelled||Thread.currentThread().isInterrupted())throw new IOException("Cancelled");}
    ParcelFileDescriptor privateCopy(Uri uri)throws Exception{
        if(uri==null||!"content".equals(uri.getScheme())||uri.getAuthority()==null)throw new IOException();
        ParcelFileDescriptor temp=null;
        try{
            ParcelFileDescriptor input=app.getContentResolver().openFileDescriptor(uri,"r",signal);
            if(input==null)throw new IOException();
            try(InputStream in=new ParcelFileDescriptor.AutoCloseInputStream(input)){
                source=in;check();
                File f=File.createTempFile("reading-",".data",app.getCacheDir());
                try(FileOutputStream out=new FileOutputStream(f)){
                    temp=ParcelFileDescriptor.open(f,ParcelFileDescriptor.MODE_READ_ONLY);
                    if(!f.delete())throw new IOException();
                    int bytes=0,n;byte[] b=new byte[32768];
                    while((n=in.read(b))!=-1){
                        check();bytes+=n;
                        if(bytes>BookService.FILE_LIMIT)throw new IOException();
                        out.write(b,0,n);
                    }
                }finally{if(f.exists())f.delete();}
            }finally{source=null;}
            check();
            ParcelFileDescriptor result=temp;temp=null;return result;
        }finally{BookService.close(temp);}
    }
    Digests.Book load(Uri uri)throws IOException{
        try(ParcelFileDescriptor file=privateCopy(uri)){return read(file);}
        catch(Exception e){
            if(e instanceof PublicError)throw (PublicError)e;
            throw new IOException("Couldn’t open this file. Select a readable document under 32 MB.");
        }
    }
    static final class PublicError extends IOException {PublicError(String message){super(message);}}
    Digests.Book read(ParcelFileDescriptor file)throws Exception{
        check();
        if(!app.bindService(new Intent(app,BookService.class),this,Context.BIND_AUTO_CREATE))throw new IOException();
        try{
            IBinder service=ready.get(12,TimeUnit.SECONDS);check();
            ParcelFileDescriptor[] channels=ParcelFileDescriptor.createPipe();
            reader=channels[0];
            try(DataInputStream in=new DataInputStream(new BufferedInputStream(new ParcelFileDescriptor.AutoCloseInputStream(channels[0])))){
                try(ParcelFileDescriptor out=channels[1]){
                    check();
                    Parcel parcel=Parcel.obtain();
                    try{
                        parcel.writeInterfaceToken(BookService.PROTOCOL);
                        parcel.writeFileDescriptor(file.getFileDescriptor());
                        parcel.writeFileDescriptor(out.getFileDescriptor());
                        if(!service.transact(BookService.READ,parcel,null,IBinder.FLAG_ONEWAY))throw new IOException();
                    }finally{parcel.recycle();}
                }
                check();
                if(in.readInt()!=1){
                    String why=Digests.clean(in.readUTF());
                    throw new PublicError(why.length()<128?why:"Cannot open this file.");
                }
                Digests.Book result=Digests.Book.read(in);check();return result;
            }finally{reader=null;}
        }finally{app.unbindService(this);}
    }
}
