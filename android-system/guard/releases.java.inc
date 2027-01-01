    private Runnable detachBack;
    private static final class SystemBack {
        static Runnable attach(Guard activity){
            android.window.OnBackInvokedDispatcher d=activity.getOnBackInvokedDispatcher();
            android.window.OnBackInvokedCallback callback=activity::back;
            d.registerOnBackInvokedCallback(android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT,callback);
            return ()->d.unregisterOnBackInvokedCallback(callback);
        }
    }
    private ReleaseStatus comparison=ReleaseStatus.baseline();
    private Thread comparing;
    private Runnable returnFromVersions;
    private void updateVersions(){
        if(comparing!=null||isDestroyed()||isFinishing())return;
        comparing=new Thread(()->{
            ReleaseStatus read=ReleaseStatus.load();
            if(Thread.currentThread().isInterrupted())return;
            main.post(()->{
                if(isDestroyed()||isFinishing())return;
                comparing=null;comparison=read;
                if(page.equals("versions"))versions(returnFromVersions);
                else if(page.equals("home"))home();
            });
        },"nu-guard-release-information");
        comparing.start();
        versions(returnFromVersions);
    }
    private void versionRow(boolean system,String value,String guide){
        String ref=guide!=null?guide:system?ReleaseStatus.BASE_DATE:ReleaseStatus.BASE_FF;
        LinearLayout cell=col();
        pad(cell,17,14);cell.setBackground(shape(panel,21,line));
        add(cell,tag(system?"Android security patch":"Firefox for Android"));
        space(cell,7);
        String version=value==null?"Unknown":value;
        add(cell,mono(version,23,fg));
        space(cell,4);
        String state=ReleaseStatus.status(this,system,value,ref,guide!=null);
        add(cell,label(state,15,fg,true));space(cell,4);
        String label=system?"Bulletin":"Stable";
        add(cell,label(label+"  "+ref+"  ·  "+(guide==null?"Saved":"Online"),13,sub,false));
        add(cell);
    }
    void versions(Runnable origin){
        returnFromVersions=origin;
        screen("versions",origin);heading("Release check","Settings","Device security",this::device);
        versionRow(true,ReleaseStatus.devicePatch(),comparison.patch);
        gap(9);
        versionRow(false,ReleaseStatus.installedFirefox(this),comparison.browser);
        gap(14);
        if(comparing!=null)hint("Checking official sites…");
        else add(pill(comparison.finished==0?"Check online":"Check again",true,()->ask("Check public releases?",
            "Read the Android security bulletin at source.android.com and the stable browser version at product-details.mozilla.org. These sites receive a standard network request. No installed versions or device identifiers are sent. No apps are installed.",
            "Check online",this::updateVersions)));
        gap(11);
        if(comparison.finished>0){
            hint("Checked · "+date(comparison.finished));
            if(comparison.patch==null||comparison.browser==null){
                gap(5);hint("Some sources could not be verified. Saved values are marked above.");
            }
        }
        if(comparison.patch==null||comparison.browser==null)hint("Saved references · "+ReleaseStatus.SNAPSHOT);
        gap(8);
        hint("A date alone cannot confirm every fix. Your device maker supplies Android updates. The emulator needs a new system build.");
        section("Antivirus");
        option("Switch","Guard updates","Engine and definition history",this::updates);
        option("Shield","Device security","Open system update settings",this::device);
        gap(12);
        hint("Android Security Bulletins · source.android.com\nFirefox · product-details.mozilla.org");
    }
