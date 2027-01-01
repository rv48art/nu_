// SPDX-License-Identifier: GPL-3.0-or-later
// Supply typed scalar input slots, then enter the unmodified native nu_ interpreter.
#define main run_nu_vm
#include "native.c"
#undef main
#include <errno.h>

int main(int argc,char **argv){
    if(argc>=3&&!strcmp(argv[1],"--event")){
        if(argc>35)return 2;
        for(int i=3;i<argc;i++){
            const char *s=argv[i];
            size_t len=strlen(s);
            if(!len||len>4097)return 2;
            if(*s=='s')mem[i-3]=str((const unsigned char *)s+1,len-1);
            else if(*s=='i'&&len>1){
                errno=0;
                char *end=NULL;
                long long value=strtoll(s+1,&end,10);
                if(errno||!end||*end||value==INT64_MIN)return 2;
                mem[i-3]=integer(value);
            }else return 2;
            init[i-3]=1;
        }
        char *args[]={argv[0],argv[2],NULL};
        return run_nu_vm(2,args);
    }
    return run_nu_vm(argc,argv);
}
