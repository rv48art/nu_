    // The IME and dialogs take precedence over a default-priority callback.
    // Keep references to Android 13 APIs in the version-specific class.
    private Runnable detachBack;
    private static final class SystemBack {
        static Runnable attach(Home activity){
            android.window.OnBackInvokedDispatcher dispatcher=activity.getOnBackInvokedDispatcher();
            android.window.OnBackInvokedCallback callback=activity::back;
            dispatcher.registerOnBackInvokedCallback(android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT,callback);
            return ()->dispatcher.unregisterOnBackInvokedCallback(callback);
        }
    }
    private final String[] backActions=new String[16];
    String backAction(boolean voice, boolean homeScreen, boolean pageOpen, boolean launcher){
        int n=(voice?8:0)|(homeScreen?4:0)|(pageOpen?2:0)|(launcher?1:0);
        if(backActions[n]!=null)return backActions[n];
        try{
            Nu vm=new Nu(getAssets().open("tokens.txt"));
            String code=read(getAssets().open("Back.nu"),2048);
            Map<String,String> args=new HashMap<>();
            args.put("listening",voice?"1":"0");
            args.put("home_screen",homeScreen?"1":"0");
            args.put("page_open",pageOpen?"1":"0");
            args.put("is_launcher",launcher?"1":"0");
            List<Object> out=vm.run(vm.compile(code,args));
            if(out.size()!=1)throw new IOException("Navigation response");
            String action=String.valueOf(out.get(0));
            if(!Arrays.asList("cancelVoice","firstPage","stayHome","background","up").contains(action))
                throw new IOException("Navigation response");
            backActions[n]=action;
            return action;
        }catch(Exception e){
            android.util.Log.w("nu_Home","Navigation policy unavailable");
            return "recover";
        }
    }
    @Override void back(){
        boolean voice=auku!=null&&auku.voice.turn!=null;
        boolean rootPage="home".equals(page);
        boolean away=pages!=null&&pages.index!=0;
        // Only ask Android for the role at the first page of Home.
        boolean launcher=!rootPage||voice||away||isHome();
        switch(backAction(voice,rootPage,away,launcher)){
            case "cancelVoice": if(voice)auku.voice.cancel();return;
            case "firstPage": if(away)pages.go(0,false);return;
            case "background": if(rootPage&&!launcher)moveTaskToBack(true);return;
            case "stayHome": return;
            case "up": if(!rootPage)super.back();return;
            default:
                if(voice)auku.voice.cancel();
                else if(!rootPage)super.back();
                else if(away)pages.go(0,false);
                else if(!launcher)moveTaskToBack(true);
        }
    }
