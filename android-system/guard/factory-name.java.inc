    static String factoryName(Engine e,String base,int index,boolean appSet)throws IOException{
        if(base==null||!base.matches("Nu_[a-zA-Z0-9_]+")||index<0||index>32)
            throw new IOException("Invalid factory app name.");
        int rule=Rules.evaluate(e.app,"FactoryName","split",index>0,"app_set",appSet);
        if(index==0&&rule==0)return base+".apk";
        if(index>0&&rule==(appSet?2:1))
            return (rule==2?base+"-":"")+"config.harures"+index+".apk";
        throw new IOException("Unexpected file layout.");
    }
