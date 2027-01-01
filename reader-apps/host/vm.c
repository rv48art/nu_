/* SPDX-License-Identifier: GPL-3.0-or-later
   The same scalar bytecode VM as the OS, with a bounded session for one file. */
#define NU_APP_HOST 1
#include "native.c"
#include <setjmp.h>
#include "file.h"

static jmp_buf cancelled;
static char printed[65537];
static size_t amount;
static uint64_t start_time;

_Noreturn static void fail(void){longjmp(cancelled,1);}
static void app_write(const void *src,size_t length){
    if(length>65536-amount||memchr(src,0,length))fail();
    memcpy(printed+amount,src,length);
    amount+=length;
}
static void reset(void){
    sp=0;depth=0;p=0;n=0;
    memset(init,0,sizeof init);
    while(heap){Block *next=heap->next;free(heap);heap=next;}
    used=0;
}
static V string_value(const char *text){
    return str((const unsigned char*)text,strlen(text));
}
static void event(const void *code,size_t length,unsigned tag,unsigned idx,const Document *file,const unsigned char *bytes,size_t size,int binary){
    if(idx>8192||clock_msec()-start_time>15000)fail();
    if(used>1048576)collect(0);
    mem[0]=integer(tag);mem[1]=integer(idx);mem[2]=integer(file->kind);
    mem[3]=string_value(file->ext);mem[4]=integer(file->size);mem[5]=string_value(file->digest);
    mem[6]=string_value(file->name);mem[7]=integer((int64_t)size);
    mem[8]=(!binary&&size)?str(bytes,size):string_value("");
    memset(init,1,9);
    if(binary)for(size_t i=0;i<128;i++){mem[9+i]=integer(i<size?bytes[i]:0);init[9+i]=1;}
    p=0;
    if(run_embedded(code,length)!=0||sp||depth)fail();
}
int emit_input(const void *code,size_t length,unsigned mode,const Document *file,char **out,size_t *count){
    reset();amount=0;
    *out=NULL;*count=0;
    if(setjmp(cancelled)){
        reset();memset(printed,0,sizeof printed);
        return 0;
    }
    start_time=clock_msec();
    event(code,length,0,0,file,NULL,0,0);
    unsigned idx=0;
    const unsigned char *data=file->data;
    size_t size=file->size;
    if(mode==LINES){
        size_t pos=size>=3&&!memcmp(data,"\xef\xbb\xbf",3)?3:0;
        while(pos<size){
            size_t begin=pos;
            while(pos<size&&data[pos]!=13&&data[pos]!=10){
                if(!data[pos]||pos-begin>=4096)fail();
                pos++;
            }
            event(code,length,1,++idx,file,data+begin,pos-begin,0);
            if(pos<size&&data[pos++]==13&&pos<size&&data[pos]==10)pos++;
        }
    }else if(mode==BYTES){
        for(size_t pos=0;pos<size;pos+=128)
            event(code,length,1,++idx,file,data+pos,size-pos>=128?128:size-pos,1);
    }
    event(code,length,2,idx,file,NULL,0,0);
    printed[amount]=0;*out=printed;*count=amount;
    reset();
    return 1;
}
