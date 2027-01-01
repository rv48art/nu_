/* HDD3 bounded loader. Secure mode reads UTF-8 password bytes from stdin to EOF. */
#include <zlib.h>
#include <openssl/evp.h>
#include <openssl/kdf.h>
#include <openssl/crypto.h>
#include <openssl/hmac.h>
static int secure_mode;
struct poly_entry { unsigned char hash[32]; unsigned char value; };
static int poly_cmp(const void *a,const void *b){const struct poly_entry *x=a,*y=b;int c=memcmp(x->hash,y->hash,32);return c?c:(int)x->value-(int)y->value;}
static void poly_reverse(unsigned char *data,size_t len,const unsigned char *key){
 for(size_t i=0;i<len;i+=4096){struct poly_entry t[256];unsigned char msg[9],inv[256];uint64_t block=i/4096;
 for(int j=0;j<8;j++)msg[j]=(unsigned char)(block>>(8*j));
 for(int j=0;j<256;j++){unsigned int l=0;msg[8]=(unsigned char)j;t[j].value=(unsigned char)j;if(!HMAC(EVP_sha256(),key,32,msg,9,t[j].hash,&l)||l!=32)fail();}
 qsort(t,256,sizeof t[0],poly_cmp);for(int j=0;j<256;j++)inv[t[j].value]=(unsigned char)j;
 for(size_t j=i;j<len&&j-i<4096;j++)data[j]=inv[data[j]];
 OPENSSL_cleanse(t,sizeof t);OPENSSL_cleanse(inv,sizeof inv);
 }
}
static void decrypt_payload(void){
 unsigned char pw[1025],root[32],key[64]; size_t len=fread(pw,1,sizeof pw,stdin);
 if(!len||len>1024||ferror(stdin)||n<54)fail();
 if(!EVP_PBE_scrypt((char*)pw,len,b+10,16,32768,8,1,64*1024*1024,root,32))fail();
 OPENSSL_cleanse(pw,sizeof pw);
 EVP_PKEY_CTX *k=EVP_PKEY_CTX_new_id(EVP_PKEY_HKDF,NULL);size_t kl=64;
 if(!k||EVP_PKEY_derive_init(k)<=0||EVP_PKEY_CTX_set_hkdf_md(k,EVP_sha256())<=0||EVP_PKEY_CTX_set1_hkdf_salt(k,b+10,16)<=0||EVP_PKEY_CTX_set1_hkdf_key(k,root,32)<=0||EVP_PKEY_CTX_add1_hkdf_info(k,(const unsigned char*)"HaruDots3 keys",14)<=0||EVP_PKEY_derive(k,key,&kl)<=0||kl!=64)fail();
 EVP_PKEY_CTX_free(k);OPENSSL_cleanse(root,32);
 EVP_CIPHER_CTX *c=EVP_CIPHER_CTX_new();int a=0,d=0;size_t ct=n-54;
 unsigned char *out=malloc(ct+16);if(!out||!c)fail();
 int ok=EVP_DecryptInit_ex(c,EVP_aes_256_gcm(),NULL,key,b+26)&&EVP_DecryptUpdate(c,NULL,&a,b,38)&&EVP_DecryptUpdate(c,out,&a,b+38,(int)ct)&&EVP_CIPHER_CTX_ctrl(c,EVP_CTRL_GCM_SET_TAG,16,b+n-16)&&EVP_DecryptFinal_ex(c,out+a,&d);
 EVP_CIPHER_CTX_free(c);
 if(!ok||(size_t)(a+d)!=ct){OPENSSL_cleanse(key,64);OPENSSL_cleanse(out,ct+16);free(out);fail();}
 if(b[5]&4){poly_reverse(out,ct,key+32); }OPENSSL_cleanse(key,64);
 memcpy(b+10,out,ct);OPENSSL_cleanse(out,ct+16);free(out);n=ct+10;
}
static void load_container(void){
 if(n<4||memcmp(b,"HDD3",4)){if(secure_mode)fail();return;}
 if(n<10||b[4]!=1||b[5]>7||(b[5]&4&&!(b[5]&2))||!!(b[5]&2)!=secure_mode)fail();
 uint32_t size=(uint32_t)b[6]|((uint32_t)b[7]<<8)|((uint32_t)b[8]<<16)|((uint32_t)b[9]<<24);
 if(size>1048576)fail();
 if(secure_mode)decrypt_payload();
 if(!(b[5]&1)){if(n-10!=size)fail();memmove(b,b+10,size);n=size;return;}
 unsigned char *out=malloc((size_t)size+1);if(!out)fail();
 z_stream z={0};z.next_in=b+10;z.avail_in=(uInt)(n-10);z.next_out=out;z.avail_out=size+1;
 if(inflateInit(&z)!=Z_OK)fail();
 int r=inflate(&z,Z_FINISH);int ok=r==Z_STREAM_END&&z.total_out==size&&z.avail_in==0;inflateEnd(&z);
 if(!ok){free(out);fail();}memcpy(b,out,size);free(out);n=size;
}

/* A registry-bound v6 file must never gain access to v7 instructions. */
static unsigned max_opcode=157;
static void bind_registry(void){
 static const unsigned char v6[32]={0xf6,0x57,0xc7,0xc0,0x3a,0x06,0x12,0x78,0x37,0x55,0x7e,0x16,0xbd,0x0f,0xc1,0x6d,0xc1,0xfd,0x4b,0x28,0x2e,0x70,0x72,0x13,0x72,0x6f,0x75,0x69,0x2f,0xe0,0x5e,0x5f};
 static const unsigned char v7[32]={0xd0,0xec,0x5c,0xdd,0x29,0xb6,0xb0,0x09,0x72,0x83,0xd4,0x68,0x40,0x1a,0xeb,0x94,0xd3,0x44,0x1c,0x12,0x38,0x51,0x3d,0xcb,0x3f,0x02,0x73,0xd1,0xfd,0x98,0xb9,0xd9};
 if(n>=4&&!memcmp(b,"HDR1",4)){
  if(n<36)fail();
  if(!memcmp(b+4,v6,32))max_opcode=152;
  else if(memcmp(b+4,v7,32))fail();
  memmove(b,b+36,n-36);
  n-=36;
 }
}
