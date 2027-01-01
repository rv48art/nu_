// SPDX-License-Identifier: GPL-3.0-or-later
// Private Android process. All calls are serialized by Machine's worker thread.
#include "engine.h"
#include <jni.h>
#include <android/bitmap.h>
#include <string.h>

static Portal *current;
#define N(fn) Java_art_nu_portal_Machine_##fn
JNIEXPORT jboolean JNICALL N(start)(JNIEnv *env,jclass type,jstring fw,jstring kernel,jstring rom,jstring disk){
    (void)type;
    if(current||!fw||!kernel||!rom||!disk)return JNI_FALSE;
    const char *f=(*env)->GetStringUTFChars(env,fw,NULL);
    const char *k=f?(*env)->GetStringUTFChars(env,kernel,NULL):NULL;
    const char *r=k?(*env)->GetStringUTFChars(env,rom,NULL):NULL;
    const char *d=r?(*env)->GetStringUTFChars(env,disk,NULL):NULL;
    if(d){
        current=portal_boot(f,k,r,d);
        (*env)->ReleaseStringUTFChars(env,disk,d);
    }
    if(r)(*env)->ReleaseStringUTFChars(env,rom,r);
    if(k)(*env)->ReleaseStringUTFChars(env,kernel,k);
    if(f)(*env)->ReleaseStringUTFChars(env,fw,f);
    return current!=NULL;
}
JNIEXPORT jboolean JNICALL N(alive)(JNIEnv *env,jclass type){
    (void)env;(void)type;return portal_live(current);
}
JNIEXPORT void JNICALL N(release)(JNIEnv *env,jclass type){
    (void)env;(void)type;
    Portal *vm=current;current=NULL;portal_stop(vm);
}
JNIEXPORT jboolean JNICALL N(freeze)(JNIEnv *env,jclass type,jboolean value){
    (void)env;(void)type;return portal_pause(current,value!=JNI_FALSE);
}
JNIEXPORT jboolean JNICALL N(send)(JNIEnv *env,jclass type,jbyteArray data){
    (void)type;
    if(!current||!data)return JNI_FALSE;
    jsize n=(*env)->GetArrayLength(env,data);
    if(n<=0||n>1500)return JNI_FALSE;
    char bytes[1500];
    (*env)->GetByteArrayRegion(env,data,0,n,(jbyte*)bytes);
    if((*env)->ExceptionCheck(env))return JNI_FALSE;
    return portal_input(current,bytes,(size_t)n);
}
JNIEXPORT jint JNICALL N(receive)(JNIEnv *env,jclass type,jbyteArray data){
    (void)type;
    if(!current||!data)return 0;
    jsize limit=(*env)->GetArrayLength(env,data);
    char bytes[8192];
    if(limit>(jsize)sizeof(bytes))limit=sizeof(bytes);
    size_t n=portal_log(current,bytes,(size_t)limit);
    if(n)(*env)->SetByteArrayRegion(env,data,0,(jsize)n,(const jbyte*)bytes);
    return (jint)n;
}
JNIEXPORT jboolean JNICALL N(copyScreen)(JNIEnv *env,jclass type,jobject dest){
    (void)type;
    const uint32_t *frame=portal_pixels(current);
    if(!dest||!frame)return JNI_FALSE;
    AndroidBitmapInfo info={0};
    if(AndroidBitmap_getInfo(env,dest,&info)!=ANDROID_BITMAP_RESULT_SUCCESS||
       info.height!=VIEW_H||info.width!=VIEW_W||info.stride<VIEW_W*4||
       info.format!=ANDROID_BITMAP_FORMAT_RGBA_8888)return JNI_FALSE;
    void *pixels=NULL;
    if(AndroidBitmap_lockPixels(env,dest,&pixels)!=ANDROID_BITMAP_RESULT_SUCCESS)return JNI_FALSE;
    for(unsigned y=0;y<VIEW_H;y++){
        uint32_t *out=(uint32_t *)((uint8_t*)pixels+info.stride*y);
        for(unsigned x=0;x<VIEW_W;x++){
            uint32_t v=frame[y*VIEW_W+x];
            out[x]=0xff000000u|((v&255u)<<16)|(v&0xff00u)|((v>>16)&255u);
        }
    }
    return AndroidBitmap_unlockPixels(env,dest)==ANDROID_BITMAP_RESULT_SUCCESS;
}
