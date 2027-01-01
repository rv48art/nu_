    List<Object> destinations(boolean cell,boolean wifi,boolean bluetooth)throws Exception{
        Nu compiler=new Nu(getAssets().open("tokens.txt"));
        Map<String,String> inputs=new HashMap<>();
        inputs.put("cellular",cell?"1":"0");
        inputs.put("wifi",wifi?"1":"0");
        inputs.put("bluetooth",bluetooth?"1":"0");
        List<Object> rows=compiler.run(compiler.compile(read(getAssets().open("Phone.nu"),8192),inputs));
        if(rows.size()!=4*(13+(cell?2:0)+(wifi?1:0)+(bluetooth?1:0)))throw new IOException("Incomplete controls");
        return rows;
    }
    static String setting(String name){
        switch(name){
            case "sim":return Settings.ACTION_NETWORK_OPERATOR_SETTINGS;
            case "dial":return Intent.ACTION_DIAL;
            case "wifi":return Settings.ACTION_WIFI_SETTINGS;
            case "bt":return Settings.ACTION_BLUETOOTH_SETTINGS;
            case "vpn":return Settings.ACTION_VPN_SETTINGS;
            case "permissions":return Settings.ACTION_PRIVACY_SETTINGS;
            case "security":return Settings.ACTION_SECURITY_SETTINGS;
            case "alert":return "android.settings.NOTIFICATION_SETTINGS";
            case "battery":return Intent.ACTION_POWER_USAGE_SUMMARY;
            case "storage":return Settings.ACTION_INTERNAL_STORAGE_SETTINGS;
            case "display":return Settings.ACTION_DISPLAY_SETTINGS;
            case "sound":return Settings.ACTION_SOUND_SETTINGS;
            case "access":return Settings.ACTION_ACCESSIBILITY_SETTINGS;
            case "system":return Settings.ACTION_DEVICE_INFO_SETTINGS;
            default:throw new IllegalArgumentException("Invalid control");
        }
    }
    void phone(){
        screen("phone",this::preferences);heading("Phone controls");
        add(tag(Build.MODEL+"   /   Android "+Build.VERSION.RELEASE));
        gap(9);hint("These controls open Android settings. Your choices stay with you.");
        try{
            PackageManager pm=getPackageManager();
            List<Object> rows=destinations(pm.hasSystemFeature(PackageManager.FEATURE_TELEPHONY),
                pm.hasSystemFeature(PackageManager.FEATURE_WIFI),pm.hasSystemFeature(PackageManager.FEATURE_BLUETOOTH));
            for(int i=0;i<rows.size();i+=4){
                String id=(String)rows.get(i),icon=(String)rows.get(i+1),name=(String)rows.get(i+2),desc=(String)rows.get(i+3);
                if(id.equals("section")){section(name);continue;}
                String action=setting(id);
                option(icon,name,desc,()->{
                    if(id.equals("dial")){
                        if(!start(new Intent(Intent.ACTION_DIAL)))note("No dialler is installed");
                    }else settings(action);
                });
            }
        }catch(Exception error){hint("Open Android settings to see all available controls.");}
        option("Settings","All settings","Open the full system settings",()->settings(Settings.ACTION_SETTINGS));
    }
