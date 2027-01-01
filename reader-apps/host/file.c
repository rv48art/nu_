/* SPDX-License-Identifier: GPL-3.0-or-later
   One explicit file. Validate the entire container before the first event. */
#define UNICODE 1
#define _UNICODE 1
#define WIN32_LEAN_AND_MEAN
#define WINVER 0x0A00
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <bcrypt.h>
#include <zlib.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>
#include "file.h"
#include "table.h"
#define BLOCK 262144u
static const unsigned char magic[8]={'n','u','_','F',13,10,26,1};

uint64_t clock_msec(void){return GetTickCount64();}
static unsigned kind(const char *ext){
    for(size_t i=0;i<sizeof extensions/sizeof extensions[0];i++)
        if(!strcmp(extensions[i].ext,ext))return extensions[i].kind;
    return 0;
}
static unsigned family(const char *ext){
    for(unsigned i=1;i<=5;i++)if(!strcmp(ext,suffixes[i]))return i;
    return 0;
}
static int letters(unsigned cp){
    size_t i=0,j=sizeof ranges/sizeof ranges[0];
    while(i<j){
        size_t mid=(i+j)/2;
        if(cp<ranges[mid][0])j=mid;
        else if(cp>ranges[mid][1])i=mid+1;
        else return 1;
    }
    return 0;
}
static int reserved(const wchar_t *s){
    if(!*s||!_wcsicmp(s,L"con")||!_wcsicmp(s,L"prn")||!_wcsicmp(s,L"aux")||!_wcsicmp(s,L"nul"))return 1;
    return wcslen(s)==4&&(!_wcsnicmp(s,L"com",3)||!_wcsnicmp(s,L"lpt",3))&&wcschr(L"0123456789\xB9\xB2\xB3",s[3]);
}
static int safe_title(const wchar_t *s,int n,char dst[201]){
    if(!n){strcpy(dst,"Untitled");return 1;}
    wchar_t t[2048],out[205];
    int count=NormalizeString(NormalizationC,s,n,t,2048);
    if(count<=0)return 0;
    int pos=0,scalars=0,bytes=0;
    for(int i=0;i<count&&scalars<96;){
        unsigned c=t[i];
        if(!c)return 0;
        int span=1;
        if(c>=0xd800&&c<=0xdbff&&i+1<count&&t[i+1]>=0xdc00&&t[i+1]<=0xdfff){
            c=0x10000+((c-0xd800)<<10)+(t[i+1]-0xdc00);span=2;
        }
        int keep=letters(c)||(c<=127&&wcschr(L" _-()+,[]&'",(wchar_t)c));
        if(!pos&&c==32){i++;continue;}
        bytes+=!keep||c<128?1:(c<2048?2:(c<=65535?3:4));
        if(bytes>200)break;
        if(keep){
            out[pos++]=t[i];
            if(span==2)out[pos++]=t[i+1];
        }else out[pos++]=L'_';
        scalars++;i+=span;
    }
    while(pos&&out[pos-1]==32)pos--;
    out[pos]=0;
    if(reserved(out)){strcpy(dst,"Untitled");return 1;}
    return WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,out,-1,dst,201,NULL,NULL)>0;
}
static int sha256(unsigned char *data,unsigned len,unsigned char digest[32]){
    BCRYPT_ALG_HANDLE alg=NULL;
    if(BCryptOpenAlgorithmProvider(&alg,BCRYPT_SHA256_ALGORITHM,NULL,0)<0)return 0;
    NTSTATUS st=BCryptHash(alg,NULL,0,data,len,digest,32);
    BCryptCloseAlgorithmProvider(alg,0);
    return st>=0;
}
static unsigned four(const unsigned char *p){
    return (unsigned)p[0]<<24|(unsigned)p[1]<<16|(unsigned)p[2]<<8|p[3];
}
static int unpack(unsigned char *raw,unsigned n,unsigned limit,unsigned expected,Document *f){
    if(n<90||memcmp(raw,magic,8)||raw[9]||raw[11]||raw[14]||raw[15]!=18||four(raw+16))return 0;
    f->kind=raw[8];
    f->size=four(raw+20);
    const unsigned e=raw[10],t=(unsigned)raw[12]*256+raw[13],payload=n-64;
    if(f->kind<1||f->kind>5||(expected&&f->kind!=expected)||e<1||e>16||t<1||t>200||f->size>limit||24+e+t>payload)return 0;
    if(memchr(raw+24,0,e+t))return 0;
    memcpy(f->ext,raw+24,e);f->ext[e]=0;
    if(kind(f->ext)!=f->kind)return 0;
    wchar_t text[201];
    char checked[201];
    int chars=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,(char*)raw+24+e,t,text,201);
    if(!chars||!safe_title(text,chars,checked)||strlen(checked)!=t||memcmp(checked,raw+24+e,t))return 0;
    snprintf(f->name,sizeof f->name,"%s.%s",checked,f->ext);
    unsigned char hash[32];
    if(!sha256(raw,n-32,hash)||memcmp(hash,raw+n-32,32))return 0;
    f->data=(unsigned char*)malloc((size_t)f->size+1);
    if(!f->data)return 0;
    unsigned pos=24+e+t,done=0;
    while(done<f->size){
        if(pos>payload||payload-pos<5)return 0;
        unsigned wanted=f->size-done;
        if(wanted>BLOCK)wanted=BLOCK;
        unsigned mode=raw[pos],stored=four(raw+pos+1);
        pos+=5;
        if(stored>payload-pos||!stored)return 0;
        if(!mode&&stored==wanted)memcpy(f->data+done,raw+pos,wanted);
        else if(mode==1&&stored<wanted){
            z_stream zip={0};
            zip.next_in=raw+pos;zip.avail_in=stored;
            zip.next_out=f->data+done;zip.avail_out=wanted+1;
            if(inflateInit(&zip)!=Z_OK)return 0;
            int rc=inflate(&zip,Z_FINISH);
            int ok=rc==Z_STREAM_END&&zip.total_out==wanted&&!zip.avail_in;
            inflateEnd(&zip);
            if(!ok)return 0;
        }else return 0;
        pos+=stored;done+=wanted;
    }
    return pos==payload;
}
int open_input(const wchar_t *path,unsigned mode,Document *f){
    static const unsigned limits[]={64u<<20,4u<<20,1u<<20};
    unsigned char *raw=NULL,hash[32];
    int ok=0;
    wchar_t full[32768],*base=NULL;
    memset(f,0,sizeof *f);
    if(!path||!*path||mode>BYTES||!wcsncmp(path,L"\\\\",2)||!wcsncmp(path,L"//",2))return 0;
    DWORD length=GetFullPathNameW(path,32768,full,&base);
    if(!length||length>=32768||!base||wcslen(base)>512||full[1]!=L':'||wcschr(full+2,L':'))return 0;
    wchar_t drive[]={full[0],':','\\',0};
    if(GetDriveTypeW(drive)==DRIVE_REMOTE)return 0;
    unsigned limit=limits[mode];
    HANDLE h=CreateFileW(full,GENERIC_READ,FILE_SHARE_READ,NULL,OPEN_EXISTING,
        FILE_FLAG_OPEN_REPARSE_POINT|FILE_FLAG_SEQUENTIAL_SCAN,NULL);
    if(h==INVALID_HANDLE_VALUE)return 0;
    BY_HANDLE_FILE_INFORMATION info;
    if(GetFileType(h)!=FILE_TYPE_DISK||!GetFileInformationByHandle(h,&info)||
       info.dwFileAttributes&(FILE_ATTRIBUTE_REPARSE_POINT|FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_DEVICE)||
       info.nFileSizeHigh||info.nFileSizeLow>limit+32768u)goto end;
    DWORD len=info.nFileSizeLow,read=0;
    raw=(unsigned char*)malloc((size_t)len+1);
    if(!raw||!ReadFile(h,raw,len,&read,NULL)||read!=len)goto end;
    const wchar_t *suffix=wcsrchr(base,L'.');
    char ext[17]={0};
    size_t elen=suffix?wcslen(suffix+1):0;
    if(elen>16)strcpy(ext,"?");
    else for(size_t i=0;i<elen;i++){
        unsigned ch=suffix[i+1];
        ext[i]=ch>127?'?':(char)((ch>='A'&&ch<='Z')?ch+32:ch);
    }
    unsigned stored=family(ext);
    if(stored||(len>=8&&!memcmp(raw,magic,8))){
        if(!stored&&*ext&&strcmp(ext,"bin"))goto end;
        if(!unpack(raw,len,limit,stored,f)||!sha256(f->data,f->size,hash)||memcmp(hash,raw+len-64,32))goto end;
    }else{
        if(len>limit)goto end;
        char checked[201];
        if(!safe_title(base,suffix?(int)(suffix-base):(int)wcslen(base),checked))goto end;
        strcpy(f->ext,kind(ext)?ext:"bin");f->kind=kind(f->ext);
        snprintf(f->name,sizeof f->name,"%s.%s",checked,f->ext);
        f->data=raw;raw=NULL;f->size=len;
        if(!f->kind||!sha256(f->data,f->size,hash))goto end;
    }
    for(unsigned i=0;i<32;++i)snprintf(f->digest+2*i,3,"%02x",(unsigned)hash[i]);
    ok=1;
end:
    CloseHandle(h);
    free(raw);
    if(!ok){free(f->data);f->data=NULL;}
    return ok;
}
