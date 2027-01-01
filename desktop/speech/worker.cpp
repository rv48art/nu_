// SPDX-License-Identifier: GPL-3.0-or-later
// nu_ OS dictation. Read one in-memory recording. The only output is a transcript.
#include "whisper.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>
#include <vector>
#if defined(_WIN32)
#include <fcntl.h>
#include <io.h>
#endif

namespace {
using Clock=std::chrono::steady_clock;
bool too_late(void* p){return Clock::now()>*static_cast<Clock::time_point*>(p);}
void silent(enum ggml_log_level,const char*,void*){}
}

int main(int argc,char** argv){
    if(argc!=3||std::strlen(argv[2])>8)return 2;
#if defined(_WIN32)
    _setmode(_fileno(stdin),_O_BINARY);
    _setmode(_fileno(stdout),_O_BINARY);
#endif
    whisper_log_set(silent,nullptr);
    if(std::strcmp(argv[2],"auto")&&whisper_lang_id(argv[2])<0)return 2;
    constexpr size_t limit=16000*2*25;
    std::vector<unsigned char> data(limit+1);
    auto n=std::fread(data.data(),1,limit+1,stdin);
    if(n>limit||n<8000||n%2||std::ferror(stdin))return 3;
    std::vector<float> pcm(n/2);
    double energy=0;
    for(size_t i=0;i<pcm.size();i++){
        const int word=data[2*i]+256*data[2*i+1];
        const float value=(word>=32768?word-65536:word)/32768.0f;
        pcm[i]=value;
        energy+=value*value;
    }
    if(energy/pcm.size()<0.000001)return 4;
    auto opts=whisper_context_default_params();
    opts.use_gpu=false;
    opts.flash_attn=false;
    std::unique_ptr<whisper_context,decltype(&whisper_free)> ctx(
        whisper_init_from_file_with_params(argv[1],opts),&whisper_free);
    if(!ctx)return 5;
    auto deadline=Clock::now()+std::chrono::seconds(46);
    auto params=whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
    params.print_progress=false;
    params.print_special=false;
    params.print_realtime=false;
    params.print_timestamps=false;
    params.no_context=true;
    params.no_timestamps=true;
    params.translate=false;
    params.language=argv[2];
    params.n_threads=3;
    params.temperature_inc=0.0f;
    params.max_tokens=200;
    params.abort_callback=too_late;
    params.abort_callback_user_data=&deadline;
    if(whisper_full(ctx.get(),params,pcm.data(),static_cast<int>(pcm.size()))!=0||Clock::now()>deadline)return 6;
    std::string text;
    for(int i=0;i<whisper_full_n_segments(ctx.get());++i){
        if(whisper_full_get_segment_no_speech_prob(ctx.get(),i)>0.7f)continue;
        const char* segment=whisper_full_get_segment_text(ctx.get(),i);
        if(segment)text.append(segment);
        if(text.size()>4096)return 7;
    }
    if(text.empty())return 4;
    return std::fwrite(text.data(),1,text.size(),stdout)==text.size()?0:8;
}
