// SPDX-License-Identifier: GPL-3.0-or-later
// Small Linux editor frontend. The register, symbol table and fusion map are generated
// from the SDK. Return 75 for the full compiler whenever this subset cannot certify a match.
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <math.h>
#include <limits.h>
#include <ctype.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <io.h>
#endif
enum { SOURCE=32768, ROWS=4096, CONSTANTS=1024, OUTPUT=262144, FALLBACK=75 };
typedef struct { const char *input,*symbol,*word;int op; } Token;
typedef struct { int a,b,value; } Combine;
#include "nu_commands.h"
typedef struct {int kind,n;char *str;uint64_t data;} Constant;
typedef struct {int op,operand;char *jump;int offset,target;} Row;
typedef struct {char *name;int pc;} Label;
static Constant pool[CONSTANTS];
static Row rows[ROWS];
static Label labels[ROWS];
static size_t k,printed;
static int nr,nc,nl,integers,compact,notation;
static char source[SOURCE+1],original[SOURCE+1];
static unsigned char binary[OUTPUT],display[OUTPUT];
#define SIZE(x) (sizeof(x)/sizeof(*(x)))
static void defer(void){exit(FALLBACK);}
static void demand(int b){if(!b)defer();}
static void byte(unsigned v){demand(k<OUTPUT&&v<256);binary[k++]=(unsigned char)v;}
static void uv(uint64_t u){
    while(u>=128){byte(128+(u&127));u>>=7;}byte((unsigned)u);
}
static uint64_t zig(uint64_t x){return (x<<1)^-(x>>63);}
static void add(const char *s,size_t n){
    if(n>OUTPUT-printed)defer();
    memcpy(display+printed,s,n);printed+=n;
}
static int space(char c){return c==' '||c=='\t';}
static int digit(char c){return c>='0'&&c<='9';}
static int ident(char c){return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||c=='_';}
static int valid_name(const char *s){
    if(!ident(*s))return 0;
    for(s++;*s;s++)if(!ident(*s)&&!digit(*s))return 0;
    return 1;
}
static void validate_utf8(const unsigned char *p){
    while(*p){
        unsigned x=*p++;
        if(x<128){demand(x>=32||x==10||x==9);continue;}
        demand(x>=194&&x<245);
        int n=x<224?1:x<240?2:3;
        x&=(1u<<(6-n))-1;
        for(int i=0;i<n;i++){demand((*p&192)==128);x=x*64+(*p++&63);}
        demand(x>=(n==1?128u:n==2?2048u:65536u)&&x<=0x10ffffu&&!(x>=0xd800&&x<0xe000));
        demand(x!=0x85&&x!=0x2028&&x!=0x2029);
    }
}
static Constant scalar(char *s){
    Constant val={0};
    if(*s=='"'){
        char *out=++s;val.str=out;val.kind=1;
        while(*s&&*s!='"'){
            unsigned char c=(unsigned char)*s++;
            demand(c>=32);
            if(c=='\\'){
                const char *escaped="\"\\/bfnrt";
                demand(*s!=0);
                const char *at=strchr(escaped,*s++);
                demand(at!=NULL);
                c="\"\\/\b\f\n\r\t"[at-escaped];
            }
            *out++=(char)c;
        }
        demand(*s=='"'&&!s[1]&&out-val.str<=4096);
        val.n=(int)(out-val.str);
        return val;
    }
    const char *p=s;
    if(*p=='-')p++;
    demand(digit(*p));
    if(*p=='0')p++;else while(digit(*p))p++;
    if(*p=='.'){val.kind=2;p++;demand(digit(*p));while(digit(*p))p++;}
    if(*p=='e'||*p=='E'){
        val.kind=2;p++;if(*p=='+'||*p=='-')p++;demand(digit(*p));
        while(digit(*p))p++;
    }
    demand(!*p&&p-s<=64);
    char *end=NULL;
    errno=0;
    if(val.kind==2){
        double d=strtod(s,&end);
        demand(!errno&&isfinite(d)&&end&&!*end);
        memcpy(&val.data,&d,sizeof(d));
    }else{
        long long v=strtoll(s,&end,10);
        demand(!errno&&v!=LLONG_MIN&&end&&!*end);
        val.data=(uint64_t)v;
    }
    return val;
}
static int constant(char *s){
    Constant v=scalar(s);
    for(int i=0;i<nc;i++){
        Constant *c=pool+i;
        if(c->kind==v.kind&&c->n==v.n&&c->data==v.data&&(!c->n||!memcmp(c->str,v.str,c->n)))return i;
    }
    demand(nc<CONSTANTS);
    if(!v.kind){
        uint64_t m=zig(v.data);
        integers+=8;
        do{compact++;m>>=7;}while(m);
    }
    pool[nc]=v;return nc++;
}
static int branch(int o){return o==12||o==13||o==14;}
static int argument(int o){return o==1||o==2||o==3||o==16||branch(o);}
static void parse_line(char *p,char *end){
    char *line=p;
    while(space(*p))p++;
    while(end>p&&space(end[-1]))*--end=0;
    demand(strncmp(p,"# @input",8)!=0);
    if(!*p||*p=='#')return;
    if(end[-1]==':'){
        end[-1]=0;demand(valid_name(p)&&nl<ROWS);
        for(int i=0;i<nl;i++)demand(strcmp(p,labels[i].name)!=0);
        labels[nl++]=(Label){p,nr};
        return;
    }
    char *q=p;
    while(*q&&!space(*q))q++;
    int len=q-p;
    if(*q)*q++=0;
    while(space(*q))q++;
    const Token *t=NULL;
    for(size_t i=0;i<SIZE(tokens);i++)if(!strcmp(tokens[i].input,p)){t=tokens+i;break;}
    demand(t&&nr<ROWS&&argument(t->op)==!!*q);
    Row *r=rows+nr++;
    r->op=t->op;r->offset=(int)(p-line);
    if(notation){
        const char *name=notation==1?t->symbol:t->word;
        add(original+(line-source),r->offset);
        add(name,strlen(name));
        const char *tail=original+(p-source)+len;
        const char *eol=strchr(tail,'\n');
        add(tail,eol?(size_t)(eol-tail):strlen(tail));
    }
    if(t->op==1)r->operand=constant(q);
    else if(branch(t->op)){demand(valid_name(q));r->jump=q;}
    else if(*q){
        demand(strlen(q)<=5);
        for(char *i=q;*i;i++)demand(digit(*i));
        int value=atoi(q);
        demand(value<=(t->op==16?4096:4095));
        r->operand=value;
    }
}
static void compile_buffer(void){
    validate_utf8((const unsigned char *)source);
    char *p=source;
    while(*p){
        char *end=strchr(p,'\n');
        int newline=end!=NULL;
        if(end)*end=0;
        else end=p+strlen(p);
        int count=nr;
        parse_line(p,end);
        if(notation&&nr==count)add(original+(p-source),end-p);
        if(notation&&newline)add("\n",1);
        p=end+newline;
    }
    demand(nr>0);
    for(int i=0;i<nr;i++)if(rows[i].jump){
        int pc=-1;
        for(int j=0;j<nl;j++)if(!strcmp(rows[i].jump,labels[j].name)){pc=labels[j].pc;break;}
        demand(pc>=0&&pc<nr);
        rows[i].operand=pc;rows[pc].target=1;
    }
    int fused=0;
    for(int i=0;i<nr;i++){
        Row *r=rows+i;
        r->offset=fused++;
        if(i+1<nr&&!rows[i+1].target){
            for(size_t j=0;j<SIZE(combos);j++){
                if(combos[j].a==r->op&&combos[j].b==rows[i+1].op){
                    r->op=combos[j].value;rows[++i].op=-1;break;
                }
            }
        }
    }
    int vm6=compact<integers;
    byte('V');byte('M');byte(vm6?'6':'5');uv(nc);
    for(int i=0;i<nc;i++){
        Constant v=pool[i];byte(v.kind);
        if(v.kind==1){
            uv(v.n);for(int j=0;j<v.n;j++)byte((unsigned char)v.str[j]);
        }else if(!v.kind&&vm6)uv(zig(v.data));
        else for(int j=0;j<8;j++)byte((v.data>>(8*j))&255);
    }
    for(int i=0;i<nr;i++){
        Row r=rows[i];if(r.op<0)continue;
        byte(r.op);if(argument(r.op))uv(branch(r.op)?rows[r.operand].offset:r.operand);
    }
}
int main(int argc,char **argv){
    if(argc!=3)return FALLBACK;
    const char *ext=strrchr(argv[1],'.');
    if(argv[1][0]=='-'||!ext||(strcmp(ext,".nu")&&strcmp(ext,".nus")))return FALLBACK;
    notation=!strcmp(argv[2],"--symbols")?1:!strcmp(argv[2],"--words")?2:0;
    if(!notation&&strcmp(argv[2],"--native"))return FALLBACK;
    FILE *f=fopen(argv[1],"rb");
    if(!f)return FALLBACK;
    struct stat s;
    if(fstat(fileno(f),&s)||!S_ISREG(s.st_mode)||s.st_size<1||s.st_size>SOURCE){fclose(f);return FALLBACK;}
    size_t size=fread(source,1,sizeof(source),f);
    fclose(f);
    if(size!=(size_t)s.st_size||size>SOURCE||memchr(source,0,size))return FALLBACK;
    memcpy(original,source,size+1);compile_buffer();
#ifdef NU_COMPARISON
#ifdef _WIN32
    _setmode(_fileno(stdout),_O_BINARY);
#endif
    if(!notation)return fwrite(binary,1,k,stdout)==k?0:2;
#else
    if(!notation){
        char path[]="/tmp/nu-program-XXXXXX";
        int fd=mkstemp(path);
        if(fd<0)defer();
        if(unlink(path)||write(fd,binary,k)!=(ssize_t)k||lseek(fd,0,SEEK_SET)!=0)defer();
        char filename[64];snprintf(filename,sizeof(filename),"/proc/self/fd/%d",fd);
        execl("/bin/nu-native","nu-native",filename,(char *)NULL);
        return FALLBACK;
    }
#endif
    return fwrite(display,1,printed,stdout)==printed?0:2;
}
