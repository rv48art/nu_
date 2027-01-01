// SPDX-License-Identifier: GPL-3.0-or-later
// User-selected HTTPS reading is performed entirely inside Linux.
static void fetch(int what){
    const char *q=web.data;
    while(*q==' ')q++;
    if(what==1)q="news";
    if(what==2)q="check";
    if(!*q){ime(1);return;}
    const char *args[]={"/bin/web",q,NULL,NULL};
    if(!strncasecmp(q,"search ",7)){
        args[1]="search";args[2]=q+7;
    }else if(strchr(q,' ')||(!strchr(q,'.')&&strcmp(q,"news")&&strcmp(q,"check"))){
        args[1]="search";args[2]=q;
    }
    if(run_job(BROWSE,args)){
        web_scroll=0;web_out[0]=0;
        if(what)set_text(&web,q);
    }
}
static void web_view(void){
    header("Web");
    int y=base_y()-75;
    if(!focus){
        button(28,134,211,65,"World news",0,FETCH,1);
        button(250,134,232,65,"Test connection",0,FETCH,2);
    }
    if(job==BROWSE){
        text(32,focus?165:280,SEMI,24,ui,"Opening a secure connection");
        if(!focus)para(33,330,439,4,REG,21,32,grey,"The first request can take a moment. Tap stop to cancel.");
    }else if(*web_out){
        multiline(NULL,web_out,focus?134:232,y-12,REG,text_scale?24:21,ink,&web_scroll,0);
    }else if(!focus){
        icon(WEB,74,324);
        text(32,455,SEMI,36,ink,"Read on Linux");
        para(33,513,441,6,REG,22,32,grey,"Enter an HTTPS address to read a page as text. Type a topic to search Wikipedia. World news loads the latest BBC headlines.");
        text(33,753,REG,19,grey,"Search terms are sent to Wikipedia.");
    }else para(32,165,439,4,REG,21,32,grey,"Enter a website or a Wikipedia topic.");
    single_entry(&web,y,"Website or topic",job==BROWSE?STOP:SUBMIT);
    if(!focus)navigation();
}
static void guard_view(void){
    header("nu_ Guard");
    icon(GUARD,74,211);
    text(32,339,SEMI,34,ink,"Linux integrity");
    para(33,391,440,4,REG,21,31,grey,
        "Check core files against the hashes built into this image and verify guest permissions.");
    button(28,505,456,71,job==VERIFY?"Stop check":"Check Linux",1,job==VERIFY?STOP:AUDIT,0);
    if(job==VERIFY)text(33,629,REG,21,grey,"Checking system files…");
    else if(guard_status)para(33,623,444,4,REG,20,28,guard_status<0?red:ink,guard_out);
    row(32,739,448,edge);
    text(32,791,REG,21,grey,"For Android app scans, use the phone app.");
    button(28,824,456,70,"Open nu_ Guard on Android",0,OPEN,GUARD_PHONE);
    navigation();
}
