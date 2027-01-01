// SPDX-License-Identifier: GPL-3.0-or-later
// Qwen3 CPU inference for the private Android Home app. No networking, file picker or tools.
#include <jni.h>
#include "llama.h"
#include <atomic>
#include <chrono>
#include <mutex>
#include <memory>
#include <string>
#include <vector>
#include <algorithm>
#include <stdexcept>

namespace {
std::once_flag backend;
std::mutex work;
std::atomic<int> stopped{0};
using Clock=std::chrono::steady_clock;
struct Deadline {int job; Clock::time_point end;};
bool cancelled(void* data){
    const auto* run=static_cast<Deadline*>(data);
    return stopped.load()==run->job || Clock::now()>run->end;
}
void quiet(enum ggml_log_level,const char*,void*){}
void ok(bool cond,const char* why){if(!cond)throw std::runtime_error(why);}
struct Path {
    JNIEnv* env; jstring file; const char* text;
    Path(JNIEnv* env,jstring s):env(env),file(s),text(env->GetStringUTFChars(s,nullptr)){}
    ~Path(){if(text)env->ReleaseStringUTFChars(file,text);}
};
}

extern "C" JNIEXPORT void JNICALL Java_art_nu_home_LocalBrain_stopNative(JNIEnv*,jclass,jint job){
    stopped.store(job);
}

extern "C" JNIEXPORT jint JNICALL Java_art_nu_home_LocalBrain_generateNative(
        JNIEnv* env,jobject self,jstring filename,jbyteArray bytes,jint job,jint maximum){
    try {
        std::lock_guard<std::mutex> guard(work);
        Deadline deadline{job,Clock::now()+std::chrono::seconds(150)};
        if(cancelled(&deadline))return -1;
        std::call_once(backend,[]{llama_log_set(quiet,nullptr);llama_backend_init();});
        ok(bytes&&filename&&maximum>0&&maximum<=224,"Invalid local request");
        jsize size=env->GetArrayLength(bytes);
        ok(size>0&&size<=12288,"Shorten the prompt");
        std::string input(static_cast<size_t>(size),0);
        env->GetByteArrayRegion(bytes,0,size,reinterpret_cast<jbyte*>(input.data()));
        if(env->ExceptionCheck())return -2;
        Path path(env,filename);
        if(!path.text)return -2;
        jclass cls=env->GetObjectClass(self);
        jmethodID send=env->GetMethodID(cls,"onBytes","([B)V");
        if(!send)return -2;
        auto params=llama_model_default_params();
        params.n_gpu_layers=0;
        using Model=std::unique_ptr<llama_model,decltype(&llama_model_free)>;
        Model model(llama_model_load_from_file(path.text,params),llama_model_free);
        ok(model!=nullptr,"Could not load the offline language model");
        const auto* vocab=llama_model_get_vocab(model.get());
        ok(vocab,"Missing vocabulary");
        std::vector<llama_token> prompt(1600);
        int n=llama_tokenize(vocab,input.data(),size,prompt.data(),static_cast<int>(prompt.size()),true,true);
        ok(n>0&&n<=1600,"Shorten the message or start a fresh chat");
        auto settings=llama_context_default_params();
        settings.n_ctx=2048; settings.n_batch=128;settings.n_ubatch=128;
        settings.n_threads=4; settings.n_threads_batch=4;
        settings.no_perf=true;
        using Context=std::unique_ptr<llama_context,decltype(&llama_free)>;
        Context ctx(llama_init_from_model(model.get(),settings),llama_free);
        ok(ctx!=nullptr,"Insufficient memory for the local assistant");
        llama_set_abort_callback(ctx.get(),cancelled,&deadline);
        using Batch=std::unique_ptr<llama_batch_ext,decltype(&llama_batch_ext_free)>;
        Batch batch(llama_batch_ext_init(ctx.get()),llama_batch_ext_free);
        ok(batch!=nullptr,"Could not allocate a model batch");
        using Sampler=std::unique_ptr<llama_sampler,decltype(&llama_sampler_free)>;
        Sampler sm(llama_sampler_chain_init(llama_sampler_chain_default_params()),llama_sampler_free);
        ok(sm!=nullptr,"Could not create sampler");
        llama_sampler_chain_add(sm.get(),llama_sampler_init_penalties(llama_vocab_n_tokens(vocab),64,1.08f,0.0f,0.0f));
        llama_sampler_chain_add(sm.get(),llama_sampler_init_top_k(20));
        llama_sampler_chain_add(sm.get(),llama_sampler_init_top_p(0.82f,1));
        llama_sampler_chain_add(sm.get(),llama_sampler_init_temp(0.6f));
        llama_sampler_chain_add(sm.get(),llama_sampler_init_dist(1781u));
        int pos=0;
        auto process=[&](const llama_token* data,int count){
            if(cancelled(&deadline))return false;
            llama_batch_ext_clear(batch.get());
            for(int i=0;i<count;i++){
                int k=llama_batch_ext_add_token(batch.get(),0,data[i]);
                llama_pos p=pos+i;
                ok(k>=0&&llama_batch_ext_set_pos(batch.get(),k,&p),"Invalid batch position");
            }
            ok(llama_batch_ext_set_output_logits(batch.get(),count-1,true),"Missing model output");
            int status=llama_process(ctx.get(),LLAMA_PROCESS_TYPE_DECODE,batch.get());
            if(cancelled(&deadline))return false;
            ok(status==0,"Local generation could not finish");
            pos+=count;
            return true;
        };
        while(pos<n){
            if(!process(prompt.data()+pos,std::min(128,n-pos)))return -1;
        }
        int generated=0;
        for(;generated<maximum;generated++){
            llama_token next=llama_sampler_sample(sm.get(),ctx.get(),-1);
            if(llama_vocab_is_eog(vocab,next))break;
            char piece[4096];
            int len=llama_token_to_piece(vocab,next,piece,sizeof(piece),0,false);
            ok(len>=0&&static_cast<size_t>(len)<=sizeof(piece),"Invalid model token");
            if(len>0){
                jbyteArray out=env->NewByteArray(len);
                if(!out)return -2;
                env->SetByteArrayRegion(out,0,len,reinterpret_cast<const jbyte*>(piece));
                env->CallVoidMethod(self,send,out);
                env->DeleteLocalRef(out);
                if(env->ExceptionCheck())return -2;
            }
            if(!process(&next,1))return -1;
        }
        return generated;
    } catch (const std::exception& e) {
        if(!env->ExceptionCheck())env->ThrowNew(env->FindClass("java/lang/IllegalStateException"),e.what());
        return -2;
    } catch (...) {
        if(!env->ExceptionCheck())env->ThrowNew(env->FindClass("java/lang/IllegalStateException"),"Local inference failed");
        return -2;
    }
}
