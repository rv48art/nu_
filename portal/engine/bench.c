// SPDX-License-Identifier: GPL-3.0-or-later
// Local VM integration test. Inputs stay on stdin, Linux diagnostics on stdout.
#include "engine.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
static void delay(void){ Sleep(20); }
static int ready(void){
    DWORD n=0;return PeekNamedPipe(GetStdHandle(STD_INPUT_HANDLE),NULL,0,NULL,&n,NULL)&&n>0;
}
#else
#include <poll.h>
#include <unistd.h>
static void delay(void){ usleep(20000); }
static int ready(void){struct pollfd p={.fd=0,.events=POLLIN};return poll(&p,1,0)>0 && (p.revents&POLLIN);}
#endif
int main(int argc,char **argv){
    if(argc!=5)return 2;
    setvbuf(stdout,NULL,_IONBF,0);
    setvbuf(stdin,NULL,_IONBF,0);
    Portal *vm=portal_boot(argv[1],argv[2],argv[3],argv[4]);
    if(!vm){fputs("Could not start guest\n",stderr);return 3;}
    unsigned frame=0;
    for(unsigned time=0;time<120000;time++){
        char buf[4096];
        size_t n;
        while((n=portal_log(vm,buf,sizeof(buf)))!=0)fwrite(buf,1,n,stdout);
        if(!portal_live(vm))break;
        if(ready()&&fgets(buf,sizeof(buf),stdin)){
            if(!strncmp(buf,"!stop",5))break;
            if(!strncmp(buf,"!pause",6))printf("\nPause %d\n",portal_pause(vm,true));
            else if(!strncmp(buf,"!resume",7))printf("\nResume %d\n",portal_pause(vm,false));
            else if(!strncmp(buf,"!frame",6)){
                char name[45];
                snprintf(name,sizeof(name),"frame%04u.bgra",frame++);
                FILE *out=fopen(name,"wb");
                if(!out)return 4;
                fwrite(portal_pixels(vm),1,VIEW_SIZE,out);
                fclose(out);
                printf("\nSaved %s\n",name);
            }else if(!portal_input(vm,buf,strlen(buf)))return 5;
        }
        delay();
    }
    bool done=!portal_live(vm);
    portal_stop(vm);
    puts(done?"Linux powered off":"Test stopped");
    return done?0:6;
}
