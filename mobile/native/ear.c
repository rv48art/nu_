// SPDX-License-Identifier: GPL-3.0-or-later
// Small ABI bridge to the published Vosk C interface. No audio or decoded text is logged.
#include <jni.h>
#include <stdint.h>
typedef struct VoskModel VoskModel;
typedef struct VoskRecognizer VoskRecognizer;
extern VoskModel *vosk_model_new(const char *);
extern void vosk_model_free(VoskModel *);
extern VoskRecognizer *vosk_recognizer_new(VoskModel *,float);
extern void vosk_recognizer_set_words(VoskRecognizer *,int);
extern int vosk_recognizer_accept_waveform_s(VoskRecognizer *,const short *,int);
extern const char *vosk_recognizer_result(VoskRecognizer *);
extern const char *vosk_recognizer_partial_result(VoskRecognizer *);
extern const char *vosk_recognizer_final_result(VoskRecognizer *);
extern void vosk_recognizer_free(VoskRecognizer *);
extern void vosk_set_log_level(int);
#define API(name) JNICALL Java_art_nu_home_LocalEar_##name
#define PTR(type,x) ((type *)(intptr_t)(x))

JNIEXPORT jlong API(load0)(JNIEnv *e,jclass c,jstring path){
    if (!path) return 0;
    const char *s=(*e)->GetStringUTFChars(e,path,NULL);
    if (!s) return 0;
    vosk_set_log_level(-1);
    VoskModel *m=vosk_model_new(s);
    (*e)->ReleaseStringUTFChars(e,path,s);
    return (jlong)(intptr_t)m;
}
JNIEXPORT void API(drop0)(JNIEnv *e,jclass c,jlong model){
    if(model)vosk_model_free(PTR(VoskModel,model));
}
JNIEXPORT jlong API(open0)(JNIEnv *e,jclass c,jlong model){
    if(!model)return 0;
    VoskRecognizer *r=vosk_recognizer_new(PTR(VoskModel,model),16000.f);
    if(r)vosk_recognizer_set_words(r,1);
    return (jlong)(intptr_t)r;
}
JNIEXPORT jint API(push0)(JNIEnv *e,jclass c,jlong decoder,jshortArray input,jint count){
    if(!decoder||!input||count<1||count>4096||(*e)->GetArrayLength(e,input)<count)return -1;
    jshort frame[4096];
    (*e)->GetShortArrayRegion(e,input,0,count,frame);
    if((*e)->ExceptionCheck(e))return -1;
    return vosk_recognizer_accept_waveform_s(PTR(VoskRecognizer,decoder),frame,count);
}
JNIEXPORT jstring API(text0)(JNIEnv *e,jclass c,jlong decoder,jint which){
    if(!decoder)return NULL;
    VoskRecognizer *r=PTR(VoskRecognizer,decoder);
    const char *text=which==2?vosk_recognizer_final_result(r):which==1?vosk_recognizer_result(r):vosk_recognizer_partial_result(r);
    return text?(*e)->NewStringUTF(e,text):NULL;
}
JNIEXPORT void API(close0)(JNIEnv *e,jclass c,jlong decoder){
    if(decoder)vosk_recognizer_free(PTR(VoskRecognizer,decoder));
}
