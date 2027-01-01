// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.pdf.PdfDocument;
import android.media.*;
import android.os.*;
import android.net.Uri;
import android.provider.*;
import android.speech.SpeechRecognizer;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.util.function.*;
import java.io.*;
import java.nio.*;
import java.util.zip.*;

final class AssistantCases {
    final Smoke t;
    final Home h;
    final Auku a;
    final Desk desk;
    static final String STORY="The lighthouse stood above a narrow channel. Each evening Mara climbed the steps and lit the lamp. The lens sent a beam across the bay. "
        +"On stormy nights the fishing boats used the beam to find the harbour. The crews followed the light to the safety of the breakwater. "
        +"One winter the lamp went out. Mara cleaned salt from the glass and repaired the switch before the boats came home.";
    AssistantCases(Smoke s){t=s;h=s.h;a=h.auku;desk=a.desk;}
    void check(boolean yes,String title){t.require(yes,title);}
    void ui(Runnable r){t.ui(r);}
    void until(BooleanSupplier ready,int seconds,String name){t.until(ready,seconds,name);}
    void stmt(String name){t.say("PASS  "+name);}
    void click(String s){t.tap(s);}
    void page(String p){t.checkPage(p);}
    void shot(String s)throws Exception{t.snap(s);}
    void emulator(){check(!t.privateUi&&(Build.HARDWARE.startsWith("ranchu")||Build.HARDWARE.startsWith("goldfish")),"Run live integration only in emulator");}
    void tools()throws Exception{
        until(()->a.grammar.isDone(),25,"grammar");
        check(t.is(()->t.find(h.root,"Ask auku_").isLongClickable()),"Hold voice input");
        ui(()->a.open(false));page("auku");shot("AukuActions");
        check(t.is(()->t.find(h.root,"Use microphone")!=null),"In-app speech control");
        t.say("Speech capability · on device "+a.voice.onPhone()+" · system "+a.voice.system());
        List<String> apps=Arrays.asList("Demo One","Demo Two","Demo Three","Demo  Three");
        check(Library.unique(apps,"demoone")==0,"Launch exact app");
        check(Library.unique(apps,"demothree")==-2,"Ambiguous app must ask");
        check(Library.unique(apps,"demo")==-1,"No prefix launch");
        check(Library.unique(apps,"")==-1,"No empty launch");
        long start=System.nanoTime();Command.Grammar grammar=a.grammar.get();
        for(int i=0;i<100;i++){
            check(grammar.parse("open Demo One").action.equals("open"),"Open");
            check(grammar.parse("Pair my Bluetooth headphones").action.equals("bluetooth"),"Pair");
            check(grammar.parse("Play music").action.equals("play"),"Music");
            check(grammar.parse("Next track").action.equals("next"),"Next");
            check(grammar.parse("translate open the camera into French").action.equals("translate"),"Do not execute the translation");
        }
        t.say("500 command parses in "+(System.nanoTime()-start)/1000000+" ms, excluding launch time");
        check(Music.key("pause")==KeyEvent.KEYCODE_MEDIA_PAUSE&&Music.key("resume")==KeyEvent.KEYCODE_MEDIA_PLAY,"Audio commands");
        check(Music.request("Solar Drift").getStringExtra(SearchManager.QUERY).equals("Solar Drift"),"Music query");
        check(Auku.panel("bluetooth").equals(Settings.ACTION_BLUETOOTH_SETTINGS),"Android pairing");
        check(Auku.panel("cast").equals(Settings.ACTION_CAST_SETTINGS),"Android cast");
        check(Auku.panel("wifi").equals(Settings.Panel.ACTION_INTERNET_CONNECTIVITY),"Android Wi-Fi");
        check(Auku.personal("what is my account number")&&!Auku.personal("what is an orbit?"),"Keep personal data local");
        ui(()->a.heard("show my games",false,true));page("auku");
        check(t.is(()->a.draft.equals("show my games")),"Low-confidence speech must stay editable");
        ui(()->{a.draft="";a.open(false);});
        click("Music");page("music");shot("Music");click("Back");
        click("Devices");page("devices");shot("Devices");click("Back");
        click("Voice & search");page("voice");shot("VoiceOptions");click("Back");
        click("Summaries");page("reader");shot("Reader");click("Back");
        click("Translate");page("translate");shot("Languages");click("Back");
        ui(()->a.submit("summarize "+STORY));
        until(()->h.page.equals("digest"),30,"local summary");
        check(!desk.excerpts.isEmpty()&&desk.excerpts.size()<=5,"Excerpt count");
        for(Digests.Pick p:desk.excerpts)check(STORY.contains(p.line),"Exact context");
        shot("Passages");
        ui(()->desk.context(desk.excerpts.get(0)));page("excerpt");shot("Context");
        ui(a::clear);
        check(t.is(()->desk.book==null&&desk.paste.isEmpty()&&desk.original.isEmpty()&&a.reply.isEmpty()),"Clear all");
        ui(()->a.submit("Translate"));
        page("translate");
        ui(()->{desk.source.setText("Good morning");desk.target.setText("Spanish");});
        shot("TranslateReady");
        ui(a::clear);
        ui(()->a.submit("open nu_ apps"));page("editions");shot("Editions");
        ui(()->h.home());
        check(t.is(()->a.voice.turn==null&&a.voice.speaker==null&&Playback.active==null),"No mic, TTS or music started");
        stmt("Typed controls, low-confidence voice transcript, summaries and the nu_ editions. No microphone or external actions.");
    }
    void transcript(String text,float score)throws Exception{
        ui(()->{
            VoicePad.Turn r=a.voice.new Turn(false,false,true);
            a.voice.turn=r;
            Bundle result=new Bundle();
            result.putStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION,new ArrayList<>(Arrays.asList(text)));
            result.putFloatArray(SpeechRecognizer.CONFIDENCE_SCORES,new float[]{score});
            r.onResults(result);
            // Late duplicate callback after close must do nothing.
            r.onResults(result);
        });
    }
    void speech()throws Exception{
        emulator();until(()->a.grammar.isDone(),25,"grammar");
        check(h.checkSelfPermission("android.permission.RECORD_AUDIO")!=PackageManager.PERMISSION_GRANTED,"Mic must be off for QA");
        ui(()->{
            View ask=t.find(h.root,"Ask auku_");check(ask!=null&&ask.isLongClickable(),"Hold target");
            VoicePad.Turn r=a.voice.new Turn(true,false,true);a.voice.turn=r;
            r.words=new TextView(h);
            Bundle partial=new Bundle();
            partial.putStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION,new ArrayList<>(Arrays.asList("open games")));
            r.onPartialResults(partial);
            check(r.words.getText().toString().equals("open games")&&h.page.equals("home"),"Partial text must not navigate");
            a.voice.cancel();r.onResults(partial);
            check(h.page.equals("home")&&a.voice.turn==null,"Cancelled recognition");
        });
        transcript("Show my games",.31f);page("auku");check(a.draft.equals("Show my games"),"Low confidence");
        transcript("Show my games",.89f);page("games");
        transcript("Music controls",.84f);page("music");
        transcript("Connect a device",.91f);page("devices");
        transcript("Summarize a book",.96f);page("reader");
        ui(a::clear);
        check(h.checkSelfPermission("android.permission.RECORD_AUDIO")!=PackageManager.PERMISSION_GRANTED,"No mic grant");
        stmt("Synthetic recognizer callbacks. Partial, cancel, discard duplicates, uncertain and routed. Microphone remained off.");
    }
    static void file(ZipOutputStream z,String key,String body)throws Exception{
        z.putNextEntry(new ZipEntry(key));z.write(body.getBytes("UTF-8"));z.closeEntry();
    }
    static byte[] epub(boolean bad)throws Exception{
        ByteArrayOutputStream data=new ByteArrayOutputStream();
        try(ZipOutputStream z=new ZipOutputStream(data)){
            file(z,"mimetype","application/epub+zip");
            file(z,"META-INF/container.xml","<container><rootfiles><rootfile full-path='OPS/main.opf'/></rootfiles></container>");
            file(z,"OPS/main.opf","<package><manifest><item id='one' href='a.xhtml'/><item id='two' href='b.xhtml'/></manifest><spine><itemref idref='one'/><itemref idref='two'/></spine></package>");
            file(z,"OPS/b.xhtml","<html><body><p>The second chapter describes a sunrise over the water.</p></body></html>");
            file(z,"OPS/a.xhtml",(bad?"<!DOCTYPE html [<!ENTITY x 'unsafe'>]>":"<!DOCTYPE html>")+"<html><head><title>hidden</title><script>do not show</script></head><body><p>"+STORY+"</p></body></html>");
        }
        return data.toByteArray();
    }
    static byte[] pdf(boolean readable)throws Exception{
        ByteArrayOutputStream data=new ByteArrayOutputStream();
        PdfDocument doc=new PdfDocument();
        try{
            for(int i=1;i<=2;i++){
                PdfDocument.Page p=doc.startPage(new PdfDocument.PageInfo.Builder(595,842,i).create());
                Paint ink=new Paint();ink.setTextSize(15);
                p.getCanvas().drawCircle(24,22,10,ink);
                if(readable)p.getCanvas().drawText("The lighthouse stands at the edge of the bay on page "+i+".",30,90,ink);
                doc.finishPage(p);
            }
            doc.writeTo(data);
        }finally{doc.close();}
        return data.toByteArray();
    }
    Digests.Book load(byte[] data)throws Exception{
        File f=File.createTempFile("nu-check-",null,h.getCacheDir());
        try{
            try(FileOutputStream dst=new FileOutputStream(f)){dst.write(data);}
            try(ParcelFileDescriptor file=ParcelFileDescriptor.open(f,ParcelFileDescriptor.MODE_READ_ONLY)){
                return new BookJob(h).read(file);
            }
        }finally{if(!f.delete())throw new AssertionError("Remove temporary fixture");}
    }
    void books()throws Exception{
        emulator();
        Digests.Book plain=load(STORY.getBytes("UTF-8"));
        check(plain.sections.get(0).equals(STORY),"Text round trip");
        check(load("Доброе утро, мир!".getBytes("UTF-16")).sections.get(0).equals("Доброе утро, мир!"),"UTF-16 document");
        Digests.Book book=load(epub(false));
        check(book.sections.size()==2&&book.sections.get(0).equals(STORY)&&book.sections.get(1).startsWith("The second"),"EPUB spine order, exclude script and head");
        for(byte[] bad:new byte[][]{epub(true),new byte[]{0,0,20,5,0},pdf(false)}){
            boolean rejected=false;try{load(bad);}catch(BookJob.PublicError x){rejected=true;}
            check(rejected,"Reject unreadable document");
        }
        Digests.Book pdf=load(pdf(true));
        check(pdf.sections.size()==2&&pdf.sections.get(1).contains("lighthouse"),"PDF extraction");
        ui(()->{desk.clearBook();desk.imported=true;desk.book=book;desk.reader();desk.summarize();});
        until(()->h.page.equals("digest"),30,"book summary");
        check(desk.excerpts.size()>1&&desk.excerpts.size()<=5,"Book highlights");
        shot("Book");ui(a::clear);stmt("Isolated reader with UTF-8, UTF-16, two ordered EPUB chapters and two PDF pages. Reject protected markup, binary and image-only PDF.");
    }
    void media()throws Exception{
        emulator();
        Uri target=MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);
        ContentValues meta=new ContentValues();
        meta.put(MediaStore.Audio.Media.DISPLAY_NAME,"nu-audio-test-"+UUID.randomUUID()+".wav");
        meta.put(MediaStore.Audio.Media.MIME_TYPE,"audio/wav");
        meta.put(MediaStore.Audio.Media.IS_PENDING,1);
        ContentResolver resolver=h.getContentResolver();
        Uri u=resolver.insert(target,meta);
        check(u!=null,"Private audio fixture");
        try{
            int bytes=16000*2*32;
            ByteBuffer data=ByteBuffer.allocate(bytes+44).order(ByteOrder.LITTLE_ENDIAN);
            data.put("RIFF".getBytes("US-ASCII")).putInt(bytes+36).put("WAVEfmt ".getBytes("US-ASCII")).putInt(16)
                .putShort((short)1).putShort((short)1).putInt(16000).putInt(32000).putShort((short)2).putShort((short)16)
                .put("data".getBytes("US-ASCII")).putInt(bytes);
            try(OutputStream output=resolver.openOutputStream(u,"w")){output.write(data.array());}
            ui(()->{
                a.music.show();
                ClipData list=ClipData.newRawUri("Sound",u);list.addItem(new ClipData.Item(u));
                Intent i=new Intent();i.setClipData(list);a.music.picked(i);
            });
            until(()->Playback.active!=null&&Playback.active.playing&&Playback.active.position()>100,20,"silent playback");
            check(t.is(()->Playback.active.duration()==32000&&Playback.active.session.isActive()),"Active session");
            shot("Playback");
            transcript("Pause music",.9f);
            check(t.is(()->Playback.active!=null&&!Playback.active.playing),"Pause by transcript");
            int pos=Playback.active.position();SystemClock.sleep(400);
            check(Math.abs(Playback.active.position()-pos)<200,"Paused time stable");
            transcript("Next song",.97f);
            until(()->Playback.active!=null&&Playback.active.index==1&&Playback.active.playing,15,"next");
            ui(()->Playback.active.seek(6200));
            until(()->Playback.active.position()>5200,10,"seek");
            transcript("Pause",.94f);transcript("Resume",.92f);
            until(()->Playback.active!=null&&Playback.active.playing,10,"resume");
            transcript("Stop music",.97f);
            until(()->Playback.active==null,10,"stop");
            stmt("Android MediaPlayer, foreground service, MediaSession, seek and spoken-command transcripts for pause, next, resume and stop. Silent generated WAV.");
        }finally{
            ui(()->{if(Playback.active!=null)Playback.active.finish(null);});
            check(resolver.delete(u,null,null)==1,"Remove test audio");
        }
    }
    void translate()throws Exception{
        emulator();
        ui(()->{a.open(false);a.submit("translate Good morning to Spanish");});
        until(()->h.page.equals("translate"),16,"translation");
        until(()->desk.writer==null&&!desk.preparing,165,"translated");
        String text=desk.translation.trim().toLowerCase(Locale.ROOT);
        t.say("Spanish fixture · "+text.substring(0,Math.min(text.length(),90)));
        check(text.contains("buen")&&(text.contains("día")||text.contains("dia")),"Spanish phrase");
        check(desk.resultState.contains("phrasebook"),"Quick translation");
        shot("Translation");
        ui(()->desk.request("Merci beaucoup into English",false));
        until(()->desk.writer==null&&!desk.preparing,165,"French");
        check(desk.translation.toLowerCase(Locale.ROOT).contains("thank"),"English phrase");
        ui(()->desk.request("Hello into Japanese",false));until(()->desk.writer==null&&!desk.preparing,165,"Japanese");
        check(desk.translation.contains("こんにちは")||desk.translation.contains("ハロー"),"Japanese phrase");
        ui(()->desk.request("The blue train arrives tomorrow into Spanish",false));
        until(()->desk.writer==null&&!desk.preparing,165,"Spanish sentence");
        String translated=desk.translation.trim().toLowerCase(Locale.ROOT);
        t.say("Spanish sentence · "+translated.substring(0,Math.min(translated.length(),140)));
        check(!desk.resultState.contains("phrasebook")&&translated.contains("tren")&&translated.contains("azul")&&translated.contains("mañana"),"Translate an unseen sentence");
        shot("ModelTranslation");
        ui(()->{a.clear();a.submit("summarize "+STORY);});
        until(()->h.page.equals("digest"),30,"local summary");
        ui(desk::overview);until(()->desk.writer==null&&!desk.preparing,165,"overview");
        check(!desk.abstractText.isEmpty()&&desk.abstractText.toLowerCase(Locale.ROOT).matches("(?s).*(?:light|boat|mara|lamp|bay|harbour).*"),"Topic in summary");
        shot("Overview");ui(a::clear);
        check(desk.abstractText.isEmpty()&&desk.translation.isEmpty()&&a.reply.isEmpty(),"No carryover");
        stmt("Offline translation fixtures and local overview. No claim of universal translation accuracy.");
    }
    void knowledge()throws Exception{
        emulator();boolean was=a.online(),had=h.prefs.contains("quick.web");
        try{
            until(()->a.grammar.isDone(),25,"grammar");
            String intro="{\"query\":{\"pages\":[{\"pageid\":12,\"extract\":\"A sample entry for the same article that was just requested.\"}]}}";
            check(WebSearch.intro(intro,"12").startsWith("A sample")&&WebSearch.intro(intro,"19").isEmpty(),"Exact article binding");
            List<WebSearch.Hit> ordered=WebSearch.reference("{\"query\":{\"pages\":[{\"index\":2,\"title\":\"Second\",\"pageid\":13,\"extract\":\"second\"},{\"index\":1,\"title\":\"First\",\"pageid\":12,\"extract\":\"first\"}]}}");
            check(ordered.size()==2&&ordered.get(0).title.equals("First")&&ordered.get(0).url.endsWith("=12")&&ordered.get(0).summary.equals("first"),"Ranked reference binding");
            ui(()->{a.online(true);a.open(false);a.web.scope=1;a.submit("What is a solar eclipse?");});
            page("web");
            until(()->a.web.search==null,30,"online");
            t.say("Providers "+(a.web.report==null?"not ready":a.web.report.count+" · unavailable "+a.web.report.offline.size()+" · hits "+a.web.report.hits.size()+" · "+a.web.report.failure)+" · "+a.web.query.length()+" query characters");
            check(a.web.report!=null&&!a.web.report.hits.isEmpty(),"Live results");
            check(!a.web.summary.isEmpty(),"Quick answer");
            for(String part:a.web.summary.split("\\n\\n")){
                int index=part.charAt(1)-'1';
                check(a.web.report.sample(a.web.report.hits.get(index)).equals(part.substring(4)),"Exact live source");
            }
            t.say("Live reference result count  "+a.web.report.hits.size());
            shot("QuickAnswer");
            ui(()->{a.clear();a.submit("web search for token=example");});
            check(t.is(()->a.web.search==null&&a.web.report==null),"No request for sensitive query");
            ui(a::clear);stmt("Knowledge lookup with exact sources and opt-in privacy filter.");
        }finally{ui(()->{if(had)h.prefs.edit().putBoolean("quick.web",was).commit();else h.prefs.edit().remove("quick.web").commit();});}
    }
    void run(String name)throws Exception{
        switch(name){
            case "actions":case "personal":tools();break;
            case "speech":speech();break;
            case "books":books();break;
            case "media":media();break;
            case "translate":translate();break;
            case "knowledge":knowledge();break;
            default:throw new AssertionError("Unknown assistant case");
        }
    }
}
