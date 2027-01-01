/* Native VM5 bounded engine. Unsupported instructions fail closed. */
#include <stdio.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <inttypes.h>
typedef struct {int t; int64_t i; double f;} V;
static unsigned char b[1048576+55]; static size_t n,p;
static V pool[4096], stack[4096], mem[4096]; static unsigned char init[4096];
static unsigned char op[1048576]; static uint32_t arg[1048576];
#ifdef NU_APP_HOST
/* Entry point for the desktop application target. Only a VM program supplied
   by the application host is accepted. No file or command-line dispatch. */
_Noreturn static void fail(void);
static void app_write(const void *src, size_t length);
static const unsigned max_opcode=157;
#else
_Noreturn static void fail(void){fputs("Invalid or unsupported native VM5 program\n",stderr);exit(1);}
#include "container_native.h"
#endif
static unsigned byte(void){if(p>=n)fail();return b[p++];}
static uint32_t var(void){uint32_t x=0;for(unsigned s=0;s<28;s+=7){unsigned c=byte();x|=(c&127u)<<s;if(!(c&128)){if(s&&!(c&127))fail();return x;}}fail();return 0;}
static uint64_t widevar(void){uint64_t x=0;for(unsigned i=0;i<10;i++){unsigned c=byte();if(i==9&&c>1)fail();x|=(uint64_t)(c&127)<<(7*i);if(!(c&128)){if(i&&c==0)fail();return x;}}fail();return 0;}
#ifndef NU_APP_HOST
#include "np1_native.h"
#endif
static uint64_t word(void){uint64_t x=0;for(unsigned s=0;s<64;s+=8)x|=(uint64_t)byte()<<s;return x;}
static V integer(int64_t x){if(x==INT64_MIN)fail();return (V){0,x,0};}
static V real(double x){if(!isfinite(x))fail();return (V){1,0,x};}
typedef struct {size_t n; unsigned char data[];} S;
typedef struct {size_t n; V data[];} A;
/* Nonmoving heap; collection only between instructions, never with C temporaries live. */
typedef struct Block {struct Block *next; size_t size; unsigned mark,kind; max_align_t align; unsigned char data[];} Block;
static Block *heap; static size_t used;
static void *alloc(size_t n,unsigned kind){if(n>8388608-used||sizeof(Block)>8388608-used-n)fail();Block *h=calloc(1,sizeof(Block)+n);if(!h)fail();h->next=heap;h->size=n;h->kind=kind;heap=h;used+=sizeof(Block)+n;return h->data;}
static int valid_utf8(const unsigned char *p,size_t n){
 for(size_t i=0;i<n;){unsigned c=p[i++],k,lo=128,hi=191;
 if(c<128)continue;
 if(c>=194&&c<=223)k=1;
 else if(c>=224&&c<=239){k=2;if(c==224)lo=160;if(c==237)hi=159;}
 else if(c>=240&&c<=244){k=3;if(c==240)lo=144;if(c==244)hi=143;}
 else return 0;
 if(k>n-i||p[i]<lo||p[i]>hi)return 0;
 i++;while(--k){if(p[i]<128||p[i]>191)return 0;i++;}
 }return 1;
}
static V str(const unsigned char *p,size_t n){if(n>16384||!valid_utf8(p,n))fail();S *s=alloc(sizeof(S)+n,2);s->n=n;memcpy(s->data,p,n);return (V){2,(int64_t)(intptr_t)s,0};}
static S *string(V v){if(v.t!=2)fail();return (S*)(intptr_t)v.i;}
static A *array(V v){if(v.t!=3)fail();return (A*)(intptr_t)v.i;}
static size_t utf(S*s){size_t n=0;for(size_t i=0;i<s->n;i++){unsigned c=s->data[i];if((c&192)!=128)n++;}return n;}
static size_t indexof(V v,size_t n){if(v.t)fail();int64_t i=v.i;if(i<0)i+=(int64_t)n;if(i<0||(uint64_t)i>=n)fail();return (size_t)i;}
static double num(V x){if(x.t>1)fail();return x.t?x.f:(double)x.i;}
static V newarray(size_t n){A *a=alloc(sizeof(A)+n*sizeof(V),3);a->n=n;return (V){3,(int64_t)(intptr_t)a,0};}
static A *vec(V v){A*a=array(v);if(!a->n||a->n>256)fail();for(size_t i=0;i<a->n;i++)num(a->data[i]);return a;}
static size_t cols(A*a){if(!a->n||a->n>64)fail();size_t c=vec(a->data[0])->n;if(c>64)fail();for(size_t i=1;i<a->n;i++)if(vec(a->data[i])->n!=c)fail();return c;}
static V matrixop(unsigned o,V av,V bv){A*a=array(av);if(o<=149||o==152){a=vec(av);if(o!=152&&a->n!=3)fail();V out=newarray(a->n);A*r=array(out);if(o==148){A*b=vec(bv);if(b->n!=3)fail();for(size_t i=0;i<3;i++){size_t j=(i+1)%3,k=(i+2)%3;r->data[i]=real(num(a->data[j])*num(b->data[k])-num(a->data[k])*num(b->data[j]));}}else{double m=o==149?0:num(a->data[0]),sum=0;for(size_t i=0;i<a->n;i++)m=fmax(m,o==149?fabs(num(a->data[i])):num(a->data[i]));if(o==149&&!m)fail();for(size_t i=0;i<a->n;i++){double x=o==149?num(a->data[i])/m:exp(num(a->data[i])-m);r->data[i]=real(x);sum+=o==149?x*x:x;}if(o==149)sum=sqrt(sum);for(size_t i=0;i<a->n;i++)r->data[i]=real(num(r->data[i])/sum);}return out;}
 size_t ac=cols(a),nr=ac,nc=a->n;A*b=NULL;if(o==150){b=array(bv);nc=cols(b);if(ac!=b->n)fail();nr=a->n;}V out=newarray(nr);A*r=array(out);for(size_t i=0;i<nr;i++){r->data[i]=newarray(nc);A*row=array(r->data[i]);for(size_t j=0;j<nc;j++){double q=0;if(o==151)q=num(array(a->data[j])->data[i]);else for(size_t k=0;k<ac;k++)q+=num(array(a->data[i])->data[k])*num(array(b->data[k])->data[j]);row->data[j]=real(q);}}return out;}
static int truth(V x){return x.t==2?string(x)->n!=0:x.t==3?array(x)->n!=0:num(x)!=0;}

static unsigned sp;
static V saved_mem[32][4096]; static unsigned char saved_init[32][4096]; static unsigned retpc[32], depth;
static void mark(V v){if(v.t<2)return;Block*h=(Block*)((unsigned char*)(intptr_t)v.i - offsetof(Block,data));h->mark=1;}
static void collect(unsigned count){
 for(unsigned i=0;i<count;i++)mark(pool[i]);
 for(unsigned i=0;i<sp;i++)mark(stack[i]);
 for(unsigned i=0;i<4096;i++)if(init[i])mark(mem[i]);
 for(unsigned j=0;j<depth;j++)for(unsigned i=0;i<4096;i++)if(saved_init[j][i])mark(saved_mem[j][i]);
 /* Iterative worklist encoded in mark states; no recursion on nested arrays. */
 int changed;do{changed=0;for(Block*h=heap;h;h=h->next)if(h->mark==1){h->mark=2;changed=1;if(h->kind==3){A*a=(A*)h->data;for(size_t i=0;i<a->n;i++){V v=a->data[i];if(v.t>=2){Block*k=(Block*)((unsigned char*)(intptr_t)v.i - offsetof(Block,data));if(!k->mark)k->mark=1;}}}}}while(changed);
 Block**p=&heap;while(*p){Block*h=*p;if(h->mark){h->mark=0;p=&h->next;}else{*p=h->next;used-=sizeof(Block)+h->size;free(h);}}
}
static V pop(void){if(!sp)fail();return stack[--sp];}
static void push(V x){if(sp>=4096)fail();stack[sp++]=x;}
#ifndef NU_APP_HOST
static void read_exact(const char *path,unsigned char *out,size_t len){FILE *f=fopen(path,"rb");if(!f)fail();int ok=fread(out,1,len,f)==len && fgetc(f)==EOF && !ferror(f);fclose(f);if(!ok)fail();}
static void verify_program(const char *pub,const char *sig){
 unsigned char key[32],signature[64],msg[sizeof("HaruDots-signature-v1\0executable")+32];
 const char domain[]="HaruDots-signature-v1\0executable";
 read_exact(pub,key,32);read_exact(sig,signature,64);memcpy(msg,domain,sizeof domain);
 unsigned int len=0;if(!EVP_Digest(b,n,msg+sizeof domain,&len,EVP_sha256(),NULL)||len!=32)fail();
 EVP_PKEY *k=EVP_PKEY_new_raw_public_key(EVP_PKEY_ED25519,NULL,key,32);EVP_MD_CTX *ctx=EVP_MD_CTX_new();
 int ok=k&&ctx&&EVP_DigestVerifyInit(ctx,NULL,NULL,NULL,k)==1&&EVP_DigestVerify(ctx,signature,64,msg,sizeof msg)==1;
 EVP_MD_CTX_free(ctx);EVP_PKEY_free(k);if(!ok)fail();
}
int main(int argc,char **argv){int signed_mode=0;if(argc>=4&&(!strcmp(argv[1],"--schema")||!strcmp(argv[1],"--schema-dir"))){if(!strcmp(argv[1],"--schema"))schema_path=argv[2];else schema_dir=argv[2];argv+=2;argc-=2;}if(argc==5&&(!strcmp(argv[1],"--trusted")||!strcmp(argv[1],"--trusted-secure"))){signed_mode=1;secure_mode=!strcmp(argv[1],"--trusted-secure");}else if(argc==3&&!strcmp(argv[1],"--secure"))secure_mode=1;else if(argc!=2)return 2;FILE*f=fopen(argv[argc-1],"rb");if(!f)return 2;n=fread(b,1,sizeof b,f);if(ferror(f)||n==sizeof b)fail();fclose(f);if(signed_mode)verify_program(argv[2],argv[3]);load_container();bind_registry();load_np1();
#else
static int run_embedded(const void *data, size_t length){
if(!data || length>1048576)fail();
n=length;memcpy(b,data,n);
#endif
if(n<4||n>1048576||(memcmp(b,"VM5",3)&&memcmp(b,"VM6",3)))fail();
int compact=b[2]=='6';p=3;unsigned count=var();if(count>4096)fail();for(unsigned j=0;j<count;j++){unsigned t=byte();uint64_t w;if(t==1){unsigned l=var();if(l>4096||l>n-p)fail();pool[j]=str(b+p,l);p+=l;continue;}if(t!=0&&t!=2)fail();if(t==0&&compact){uint64_t u=widevar();w=(u>>1)^(0-(u&1));}else w=word();if(t==0){int64_t i;memcpy(&i,&w,8);pool[j]=integer(i);}else{double d;memcpy(&d,&w,8);pool[j]=real(d);}}
unsigned rows=0;while(p<n){if(rows>=100000)fail();unsigned o=byte();if(o>28&&(o<128||o>max_opcode))fail();op[rows]=o;if(o==1||o==2||o==3||o==12||o==13||o==14||o==16)arg[rows]=var();rows++;}for(unsigned j=0;j<rows;j++){unsigned o=op[j],a=arg[j];if((o==1&&a>=count)||((o==2||o==3)&&a>=4096)||(o==16&&a>4096)||((o==12||o==13||o==14)&&a>=rows))fail();}
unsigned pc=0,outputs=0,pending=0;size_t output_bytes=0;for(unsigned step=0;step<100000;step++){if(used>4194304 && step%32==0)collect(count);unsigned o,a=0;if(pending){o=pending;pending=0;}else{if(pc>=rows)fail();o=op[pc];a=arg[pc++];if(o>=153&&o<=157){static const unsigned first[]={146,128,130,145,141},second[]={128,25,146,146,146};pending=second[o-153];o=first[o-153];}}V x,y;int64_t z;double d,e;switch(o){case 0:if(depth)fail();return 0;case 1:push(pool[a]);break;case 2:if(!init[a])fail();push(mem[a]);break;case 3:mem[a]=pop();init[a]=1;break;case 11:x=pop();if(++outputs>4096)fail();
#ifdef NU_APP_HOST
{
    if(x.t==2){
        S*s=string(x);output_bytes+=s->n;if(output_bytes>65536)fail();
        app_write(s->data,s->n);
    }else{
        if(x.t==3)fail();
        char value[96];
        int length=x.t?snprintf(value,sizeof value,"%.17g",x.f):snprintf(value,sizeof value,"%" PRId64,x.i);
        if(length<0||(size_t)length>=sizeof value)fail();
        app_write(value,(size_t)length);
    }
    app_write("\n",1);
}
#else
if(x.t==2){S*s=string(x);output_bytes+=s->n;if(output_bytes>65536)fail();fwrite(s->data,1,s->n,stdout);putchar(10);}else if(x.t==3)fail();else if(x.t)printf("%.17g\n",x.f);else printf("%" PRId64 "\n",x.i);
#endif
break;case 12:pc=a;break;case 13:if(!truth(pop()))pc=a;break;case 14:if(depth>=32)fail();memcpy(saved_mem[depth],mem,sizeof mem);memcpy(saved_init[depth],init,sizeof init);retpc[depth++]=pc;memset(init,0,sizeof init);pc=a;break;case 15:if(!depth)fail();--depth;memcpy(mem,saved_mem[depth],sizeof mem);memcpy(init,saved_init[depth],sizeof init);pc=retpc[depth];break;case 16:{if(a>sp)fail();A *v=alloc(sizeof(A)+(size_t)a*sizeof(V),3);v->n=a;memcpy(v->data,stack+sp-a,a*sizeof(V));sp-=a;push((V){3,(int64_t)(intptr_t)v,0});break;}
case 17:y=pop();x=pop();if(x.t==3){A*v=array(x);push(v->data[indexof(y,v->n)]);}else{S*s=string(x);size_t k=indexof(y,utf(s)),i=0;while(k){i++;while(i<s->n&&(s->data[i]&192)==128)i++;k--;}size_t j=i+1;while(j<s->n&&(s->data[j]&192)==128)j++;push(str(s->data+i,j-i));}break;
case 18:x=pop();push(integer(x.t==3?array(x)->n:utf(string(x))));break;
case 28:{V v=pop();y=pop();A*a=array(pop());if(v.t==3)fail();a->data[indexof(y,a->n)]=v;break;}
case 128:x=pop();if(!x.t){if(__builtin_mul_overflow(x.i,x.i,&z))fail();push(integer(z));}else{d=num(x);push(real(d*d));}break;case 129:y=pop();x=pop();push(real(hypot(num(x),num(y))));break;case 130:{V v=pop();y=pop();x=pop();if(x.t>1||y.t>1||v.t>1)fail();if(!x.t&&!y.t&&!v.t){if(__builtin_add_overflow(y.i,v.i,&z)||__builtin_add_overflow(x.i,z,&z))fail();push(integer(z));}else push(real(num(x)+(num(y)+num(v))));break;}case 131:y=pop();x=pop();push(real(num(x)/2+num(y)/2));break;case 132:x=pop();if(!x.t)push(integer(x.i<0?-x.i:x.i));else push(real(fabs(num(x))));break;
case 133:case 134:y=pop();x=pop();if(x.t>1||y.t>1)fail();{long double l=x.t?(long double)x.f:x.i,r=y.t?(long double)y.f:y.i;push((o==133?l<=r:l>=r)?x:y);}break;
case 135:{V hi=pop(),lo=pop(),v=pop();if(hi.t>1||lo.t>1||v.t>1)fail();long double h=hi.t?(long double)hi.f:hi.i,l=lo.t?(long double)lo.f:lo.i,q=v.t?(long double)v.f:v.i;if(l>h)fail();push(q<l?lo:q>h?hi:v);break;}
case 136:{V y2=pop(),x2=pop(),y1=pop(),x1=pop();push(real(hypot(num(x1)-num(x2),num(y1)-num(y2))));break;}
case 137:{S*r=string(pop()),*l=string(pop());push(integer(l->n==r->n&&!memcmp(l->data,r->data,l->n)));break;}
case 138:{A*v=array(pop());double sum=0;for(size_t i=0;i<v->n;i++){sum+=num(v->data[i]);if(!isfinite(sum))fail();}push(real(sum));break;}
case 139:{double y2=num(pop()),x2=num(pop()),y1=num(pop()),x1=num(pop());push(real(x1*x2+y1*y2));break;}
case 140:{double z2=num(pop()),y2=num(pop()),x2=num(pop()),z1=num(pop()),y1=num(pop()),x1=num(pop());push(real(hypot(hypot(x1-x2,y1-y2),z1-z2)));break;}
case 141:case 142:case 143:case 144:{A*v=array(pop());if(!v->n)fail();double q=num(v->data[0]),sum=0;for(size_t i=0;i<v->n;i++){double t=num(v->data[i]);if(o==142)q=fmin(q,t);else if(o==143)q=fmax(q,t);else sum+=t;}if(o==141||o==144){q=sum/v->n;if(!isfinite(q))fail();if(o==144){sum=0;for(size_t i=0;i<v->n;i++){double t=num(v->data[i])-q;sum+=t*t;}q=sum/v->n;}}push(real(q));break;}
case 145:{double z2=num(pop()),y2=num(pop()),x2=num(pop()),z1=num(pop()),y1=num(pop()),x1=num(pop());push(real(x1*x2+y1*y2+z1*z2));break;}
case 146:push(real(fmax(0,num(pop()))));break;
case 148:case 149:case 150:case 151:case 152:{V bv=integer(0);if(o==148||o==150)bv=pop();V av=pop();push(matrixop(o,av,bv));break;}
case 147:{double t=num(pop()),u=exp(-fabs(t));push(real(t>=0?1/(1+u):u/(1+u)));break;}
case 19:pop();break;case 25:push(real(sqrt(num(pop()))));break;case 26:push(real(sin(num(pop()))));break;case 27:push(real(cos(num(pop()))));break;default:y=pop();x=pop();if(o==4&&x.t==2&&y.t==2){S*l=string(x),*r=string(y);if(utf(l)+utf(r)>4096)fail();unsigned char tmp[32768];memcpy(tmp,l->data,l->n);memcpy(tmp+l->n,r->data,r->n);push(str(tmp,l->n+r->n));break;}d=num(x);e=num(y);if(o==9||o==10||(o>=20&&o<=23)){long double l=x.t?(long double)x.f:x.i,r=y.t?(long double)y.f:y.i;push(integer(o==9?l<r:o==10?l==r:o==20?l<=r:o==21?l>r:o==22?l>=r:l!=r));break;}if(o==24){if(e==0)fail();push(real(d/e));break;}if(!x.t&&!y.t){if(o==4){if(__builtin_add_overflow(x.i,y.i,&z))fail();}else if(o==5){if(__builtin_sub_overflow(x.i,y.i,&z))fail();}else if(o==6){if(__builtin_mul_overflow(x.i,y.i,&z))fail();}else if(o==7||o==8){if(!y.i)fail();int64_t q=x.i/y.i,r=x.i%y.i;if(r&&((r<0)!=(y.i<0))){q--;r+=y.i;}z=o==7?q:r;}else fail();push(integer(z));}else{if(o==4)push(real(d+e));else if(o==5)push(real(d-e));else if(o==6)push(real(d*e));else fail();} }}fail();}
