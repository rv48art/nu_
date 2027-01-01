// SPDX-License-Identifier: GPL-3.0-or-later
// nu_ OS offline CPU model worker. A single bounded prompt on stdin, text on stdout.
// This process has no desktop action dispatcher, HTTP listener or conversation store.
#include "llama.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#if defined(_WIN32)
#include <fcntl.h>
#include <io.h>
#endif

namespace {
using Clock=std::chrono::steady_clock;
bool cancelled(void* data){return Clock::now()>*static_cast<Clock::time_point*>(data);}
void quiet(enum ggml_log_level,const char*,void*){}
void ok(bool cond,const char* why){if(!cond)throw std::runtime_error(why);}
int number(const char* arg,int cap){
    char *end=nullptr;
    auto value=std::strtol(arg,&end,10);
    ok(*arg&&end&&!*end&&value>0&&value<=cap,"Invalid generation limit");
    return static_cast<int>(value);
}
struct Backend {
    Backend(){llama_log_set(quiet,nullptr);llama_backend_init();}
    ~Backend(){llama_backend_free();}
};
}
int main(int argc,char** argv){
    try{
        ok(argc==4,"Usage: nu-model MODEL MAX_OUTPUT THREADS");
        const int maximum=number(argv[2],512),threads=number(argv[3],8);
#ifdef _WIN32
        _setmode(_fileno(stdin),_O_BINARY);
        _setmode(_fileno(stdout),_O_BINARY);
#endif
        std::string input(12289,0);
        int size=static_cast<int>(std::fread(input.data(),1,input.size(),stdin));
        ok(!std::ferror(stdin)&&size>0&&size<=12288,"Shorten the prompt");
        ok(std::memchr(input.data(),0,size)==nullptr,"Invalid text");
        auto deadline=Clock::now()+std::chrono::seconds(150);
        Backend backend;
        auto params=llama_model_default_params();
        params.n_gpu_layers=0;
        using Model=std::unique_ptr<llama_model,decltype(&llama_model_free)>;
        Model model(llama_model_load_from_file(argv[1],params),llama_model_free);
        ok(model!=nullptr,"Could not load the offline language model");
        const auto* vocab=llama_model_get_vocab(model.get());
        ok(vocab,"Missing vocabulary");
        std::vector<llama_token> prompt(1600);
        int n=llama_tokenize(vocab,input.data(),size,prompt.data(),static_cast<int>(prompt.size()),true,true);
        ok(n>0&&n<=1600,"Shorten the message or start a fresh chat");
        auto settings=llama_context_default_params();
        settings.n_ctx=2048; settings.n_batch=128;settings.n_ubatch=128;
        settings.n_threads=threads; settings.n_threads_batch=threads;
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
            if(!process(prompt.data()+pos,std::min(128,n-pos)))return 4;
        }
        int generated=0;
        for(;generated<maximum;generated++){
            llama_token next=llama_sampler_sample(sm.get(),ctx.get(),-1);
            if(llama_vocab_is_eog(vocab,next))break;
            char piece[4096];
            int len=llama_token_to_piece(vocab,next,piece,sizeof(piece),0,false);
            ok(len>=0&&static_cast<size_t>(len)<=sizeof(piece),"Invalid model token");
            if(len>0){
                ok(std::fwrite(piece,1,len,stdout)==static_cast<size_t>(len)&&std::fflush(stdout)==0,
                   "Could not write result");
            }
            if(!process(&next,1))return 4;
        }
        return generated==0?3:0;
    } catch (const std::exception& e) {
        std::fprintf(stderr,"%s\n",e.what());return 2;
    } catch (...) {
        std::fputs("Local inference stopped\n",stderr);return 2;
    }
}
