// SPDX-License-Identifier: GPL-3.0-or-later
// Open a private copy. System sources always live on the read-only volume.
typedef struct {const char *name,*title,*info;} Example;
static const Example examples[]={
    {"","Blank program","Start writing nu_"},
    {"hello.nu","First program","Print a greeting and multiply"},
    {"Count.nu","Countdown","Store a value and loop"},
    {"Vector.nu","Vectors","Try dot products and ReLU"},
    {"Ask.nu","auku_","Inspect the assistant skills"},
    {"Home.nu","Home","Inspect app order and labels"},
    {"Calculate.nu","Calculator","See how the math works"},
    {"Portal.nu","nu_ Portal","Inspect shutdown decisions"}
};
static void programs_view(void){
    header("Programs");
    text(32,152,SEMI,19,ui,"EXAMPLES");
    for(int i=0;i<8;i++){
        int y=i<4?171+83*i:560+83*(i-4);
        row(32,y,448,edge);
        text(32,y+35,SEMI,22,ink,examples[i].title);
        text(32,y+65,REG,18,grey,examples[i].info);
        arrow(454,y+40,1,ui);
        hit(24,y,464,82,SAMPLE,i);
    }
    text(32,539,SEMI,19,ui,"SYSTEM SOURCE");
    navigation();
}
static int is_program(const char *s){
    const char *suffix=strrchr(s,'.');
    return suffix&&(!strcmp(suffix,".nu")||!strcmp(suffix,".nus"));
}
static void choose_program(int i){
    if(i<0||i>=(int)(sizeof(examples)/sizeof(*examples)))return;
    if(!i){set_text(&reader,"");strcpy(selected,"New program");}
    else{
        char path[128];snprintf(path,sizeof(path),LIB "%s",examples[i].name);
        if(read_file(path,reader.data,sizeof(reader.data))<0){message("Could not open this example");return;}
        snprintf(selected,sizeof(selected),"%s",examples[i].name);
    }
    reader_from=PROGRAMS;reader.scroll=0;
    open_app(VIEW);
}
static void copy_program(void){
    if(job||studio.locked){message("Finish the current task first");return;}
    if(!save(&studio)){message("Free space before continuing");return;}
    char backup[80]="";
    struct stat s;
    if(lstat(studio.name,&s)==0){
        if(!S_ISREG(s.st_mode)||s.st_size>MAXTEXT){message("Review Main.nu in Files");return;}
        if(!strcmp(studio.data,reader.data)){show_output=0;open_app(STUDIO);return;}
        if(s.st_size>0){
            int saved=0;
            for(int i=1;i<=128;i++){
                snprintf(backup,sizeof(backup),"Program-%03d.nu",i);
                if(!link(studio.name,backup)){saved=1;break;}
                if(errno!=EEXIST)break;
            }
            if(!saved){message("Keep a backup in Files first");return;}
        }
    }else if(errno!=ENOENT){message("Check Main.nu before continuing");return;}
    // Atomic replacement breaks only the editor's link. The prior version stays accessible.
    if(!write_file(studio.name,reader.data)){message("Could not save your new program");return;}
    show_output=0;studio.scroll=0;
    open_app(STUDIO);
    if(*backup){char msg[100];snprintf(msg,sizeof(msg),"Previous code in %s",backup);message(msg);}
}
static void preview_program(void){
    int empty=!*reader.data&&reader_from==PROGRAMS;
    if(empty){
        text(32,280,SEMI,29,ink,"A clean editor");
        para(32,344,437,4,REG,22,32,grey,"Your previous code stays in Files. Open a saved .nu file there to copy it back to Studio.");
    }else{
        rounded(24,207,464,507,22,paper);
        multiline(NULL,*reader.data?reader.data:"Empty program",218,712,MONO,text_scale?23:20,ink,&reader.scroll,0);
        text(33,774,REG,19,grey,reader_from==PROGRAMS?"Previous code stays in Files.":"Make a copy without changing this file.");
    }
    button(28,812,456,76,empty?"Start new program":"Copy to Studio",1,COPY_PROGRAM,0);
    navigation();
}
