// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.files;
import android.graphics.*;
import android.media.*;
import android.os.SystemClock;
import java.io.*;
import java.nio.*;
import java.util.*;

final class Media {
    static final long IMAGE_PIXELS=16777216, AUDIO_LIMIT=0x7ffffff0L;
    static final Set<String> BITMAP=new HashSet<>(Arrays.asList("png","jpg","jpeg","webp","bmp","heif","heic","avif"));
    static final Set<String> AUDIO=new HashSet<>(Arrays.asList("aac","m4a","mp3","ogg","oga","opus","flac","amr","wav","wave"));
    static final Set<String> VIDEO=new HashSet<>(Arrays.asList("m4v","mp4","mov","3gpp","3gp","webm","mkv","avi"));

    static void need(boolean ok,String message)throws IOException{Container.need(ok,message);}
    static void active()throws InterruptedIOException{
        if(Thread.currentThread().isInterrupted())throw new InterruptedIOException("Cancelled.");
    }
    static Bitmap image(File f,boolean thumb)throws IOException{
        BitmapFactory.Options opts=new BitmapFactory.Options();
        opts.inJustDecodeBounds=true;opts.inSampleSize=1;
        BitmapFactory.decodeFile(f.getPath(),opts);
        need(opts.outWidth>0&&opts.outHeight>0,"This picture cannot be decoded.");
        need(opts.outWidth<=32768&&opts.outHeight<=32768,"Picture dimensions are too large.");
        long pixels=(long)opts.outWidth*opts.outHeight;
        if(!thumb)need(pixels<=IMAGE_PIXELS,"Convert photos up to 16 megapixels. The original can still be exported.");
        if(thumb)while(pixels/opts.inSampleSize/opts.inSampleSize>1600000)opts.inSampleSize*=2;
        opts.inJustDecodeBounds=false;
        Bitmap result=BitmapFactory.decodeFile(f.getPath(),opts);
        need(result!=null,"Cannot decode this image.");
        return result;
    }
    static void picture(File source,File dst,String ext)throws IOException{
        Bitmap b=image(source,false);
        try(OutputStream out=new BufferedOutputStream(new FileOutputStream(dst))){
            Bitmap.CompressFormat type="png".equals(ext)?Bitmap.CompressFormat.PNG:
                "jpg".equals(ext)?Bitmap.CompressFormat.JPEG:Bitmap.CompressFormat.WEBP;
            if(type==Bitmap.CompressFormat.JPEG&&b.hasAlpha()){
                Bitmap bg=Bitmap.createBitmap(b.getWidth(),b.getHeight(),Bitmap.Config.ARGB_8888);
                Canvas c=new Canvas(bg);
                c.drawColor(Color.WHITE);
                c.drawBitmap(b,0,0,null);
                b.recycle();b=bg;
            }
            need(b.compress(type,94,out),"Image export failed.");
        }finally{b.recycle();}
    }

    static int val(MediaFormat fmt,String key,int fallback){
        return fmt.containsKey(key)?fmt.getInteger(key):fallback;
    }
    static void header(RandomAccessFile out,int rate,int channels,long total)throws IOException{
        need(rate>=8000&&rate<=384000&&channels>0&&channels<=8&&total>0&&total<=AUDIO_LIMIT&&total%(channels*2)==0,"Invalid audio format.");
        ByteBuffer b=ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN);
        b.putInt(0x46464952).putInt((int)(36+total)).putInt(0x45564157);
        b.putInt(0x20746d66).putInt(16).putShort((short)1).putShort((short)channels);
        b.putInt(rate).putInt(rate*channels*2).putShort((short)(2*channels)).putShort((short)16);
        b.putInt(0x61746164).putInt((int)total);
        out.seek(0);out.write(b.array());
    }
    static void wav(File source,File dst)throws IOException{
        MediaExtractor input=new MediaExtractor();
        MediaCodec decoder=null;
        try(FileInputStream file=new FileInputStream(source);RandomAccessFile out=new RandomAccessFile(dst,"rw")){
            input.setDataSource(file.getFD());
            MediaFormat fmt=null;
            for(int i=0;i<Math.min(32,input.getTrackCount());i++){
                MediaFormat next=input.getTrackFormat(i);
                if(next.getString(MediaFormat.KEY_MIME).startsWith("audio/")){
                    input.selectTrack(i);
                    fmt=next;break;
                }
            }
            need(fmt!=null,"This file has no readable audio track.");
            String mime=fmt.getString(MediaFormat.KEY_MIME);
            decoder=MediaCodec.createDecoderByType(mime);
            decoder.configure(fmt,null,null,0);
            decoder.start();
            MediaCodec.BufferInfo bi=new MediaCodec.BufferInfo();
            int rate=val(fmt,MediaFormat.KEY_SAMPLE_RATE,0),channels=val(fmt,MediaFormat.KEY_CHANNEL_COUNT,0);
            int encoding=AudioFormat.ENCODING_PCM_16BIT;
            long total=0,budget=Math.min(AUDIO_LIMIT,dst.getParentFile().getUsableSpace()-(64L<<20));
            boolean end=false;
            out.setLength(0);out.seek(44);
            long last=SystemClock.elapsedRealtime();
            byte[] buf=new byte[65536];
            while(true){
                active();
                need(SystemClock.elapsedRealtime()-last<20000,"The audio decoder stopped responding.");
                if(!end){
                    int index=decoder.dequeueInputBuffer(12000);
                    if(index>=0){
                        ByteBuffer b=decoder.getInputBuffer(index);b.clear();
                        int n=input.readSampleData(b,0);
                        if(n<0){
                            end=true;decoder.queueInputBuffer(index,0,0,0,MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                        }else{
                            decoder.queueInputBuffer(index,0,n,Math.max(0,input.getSampleTime()),0);
                            input.advance();
                        }
                        last=SystemClock.elapsedRealtime();
                    }
                }
                int index=decoder.dequeueOutputBuffer(bi,12000);
                if(index==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED){
                    MediaFormat actual=decoder.getOutputFormat();
                    int newRate=actual.getInteger(MediaFormat.KEY_SAMPLE_RATE);
                    int newChannels=actual.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
                    need(total==0||newRate==rate&&newChannels==channels,"The track changes format.");
                    rate=newRate;channels=newChannels;
                    encoding=val(actual,MediaFormat.KEY_PCM_ENCODING,AudioFormat.ENCODING_PCM_16BIT);
                    need(encoding==AudioFormat.ENCODING_PCM_16BIT||encoding==AudioFormat.ENCODING_PCM_FLOAT,"Unsupported audio precision.");
                }else if(index>=0){
                    last=SystemClock.elapsedRealtime();
                    if(bi.size>0&&(bi.flags&MediaCodec.BUFFER_FLAG_CODEC_CONFIG)==0){
                        ByteBuffer chunk=decoder.getOutputBuffer(index).duplicate().order(ByteOrder.LITTLE_ENDIAN);
                        chunk.position(bi.offset);chunk.limit(bi.offset+bi.size);
                        while(chunk.remaining()>0){
                            int n;
                            if(encoding==AudioFormat.ENCODING_PCM_16BIT){
                                n=Math.min(buf.length,chunk.remaining());chunk.get(buf,0,n);
                            }else{
                                need(chunk.remaining()%4==0,"Truncated audio frame.");
                                n=0;
                                while(n<buf.length&&chunk.remaining()>=4){
                                    int s=Math.max(-32768,Math.min(32767,Math.round(chunk.getFloat()*32768)));
                                    buf[n++]=(byte)s;buf[n++]=(byte)(s>>>8);
                                }
                            }
                            total+=n;
                            need(total<=budget,"Not enough space or audio exceeds the 2 GiB export limit.");
                            out.write(buf,0,n);
                        }
                    }
                    decoder.releaseOutputBuffer(index,false);
                    if((bi.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0)break;
                }
            }
            header(out,rate,channels,total);
        }finally{
            if(decoder!=null)decoder.release();
            input.release();
        }
    }

    /** Rewrap the first compatible track of each kind. No hidden re-encoding. */
    static void mp4(File source,File dst)throws IOException{
        MediaExtractor input=new MediaExtractor();
        MediaMuxer mux=null;
        try(FileInputStream file=new FileInputStream(source)){
            input.setDataSource(file.getFD());
            mux=new MediaMuxer(dst.getPath(),MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
            HashMap<Integer,Integer> tracks=new HashMap<>();
            boolean video=false,audio=false;
            int samples=0;
            for(int i=0;i<Math.min(input.getTrackCount(),32);i++){
                MediaFormat fmt=input.getTrackFormat(i);
                String mime=fmt.getString(MediaFormat.KEY_MIME);
                if(mime.startsWith("video/")&&!video){
                    need(mime.equals("video/avc")||mime.equals("video/hevc")||mime.equals("video/mp4v-es"),"MP4 needs H.264, HEVC or MPEG-4 video.");
                    video=true;
                    int rotate=val(fmt,MediaFormat.KEY_ROTATION,0);
                    if(rotate==90||rotate==180||rotate==270)mux.setOrientationHint(rotate);
                }else if(mime.startsWith("audio/")&&!audio){
                    need(mime.equals("audio/mp4a-latm"),"Use a movie with AAC audio for MP4 export.");
                    audio=true;
                }else continue;
                tracks.put(i,mux.addTrack(fmt));input.selectTrack(i);
            }
            need(video,"No compatible video track.");
            mux.start();
            ByteBuffer data=ByteBuffer.allocateDirect(8<<20);
            MediaCodec.BufferInfo meta=new MediaCodec.BufferInfo();
            long limit=dst.getParentFile().getUsableSpace()-(64L<<20),bytes=0;
            while(input.getSampleTrackIndex()>=0){
                active();
                need(input.getSampleSize()<=data.capacity(),"A video frame is too large.");
                int flags=input.getSampleFlags();
                need((flags&MediaExtractor.SAMPLE_FLAG_ENCRYPTED)==0,"Cannot remux a protected track.");
                data.clear();
                int n=input.readSampleData(data,0);if(n<0)break;
                bytes+=n;
                need(bytes<=limit,"Not enough free space for this movie.");
                meta.set(0,n,input.getSampleTime(),(flags&MediaExtractor.SAMPLE_FLAG_SYNC)!=0?MediaCodec.BUFFER_FLAG_KEY_FRAME:0);
                mux.writeSampleData(tracks.get(input.getSampleTrackIndex()),data,meta);
                samples++;
                if(!input.advance())break;
            }
            need(samples>0,"No readable video frames.");mux.stop();
        }finally{if(mux!=null)mux.release();input.release();}
    }
}
