/* SPDX-License-Identifier: BSD-3-Clause
 * Streaming rational-rate FIR interpolation; coefficient tables stay const.
 */
#include "sample_rate.h"
#include <string.h>
#include "fir_cache.h"
bool sample_rate_init(sample_rate *s,unsigned rate,unsigned channels){
    if(!s)return false;
    memset(s,0,sizeof(*s));
    bool supported=rate==8000||rate==11025||rate==12000||rate==16000||rate==22050||
        rate==24000||rate==32000||rate==44100||rate==48000;
    if(!supported||(channels!=1&&channels!=2))return false;
    s->rate=rate;s->channels=channels;return true;
}
static int16_t quantize(int32_t value){
    int32_t magnitude=value<0?-value:value;
    int32_t sample=(magnitude+8192)>>14;if(value<0)sample=-sample;
    if(sample>32767)return 32767;
    if(sample< -32768)return -32768;
    return (int16_t)sample;
}
static inline __attribute__((always_inline)) void pair_mac(int32_t *l,int32_t *r,int32_t c,uint32_t samples){
#if defined(__arm__) && defined(__ARM_FEATURE_DSP)
    __asm__("smlawb %0, %2, %3, %0\n\t"
            "smlawt %1, %2, %3, %1" : "+&r"(*l),"+&r"(*r) : "r"(c),"r"(samples) : "cc");
#else
    int64_t a=(int64_t)c*(int16_t)samples,b=(int64_t)c*(int16_t)(samples>>16);
    *l+=(int32_t)(a>=0?a/65536:-((-a+65535)/65536));
    *r+=(int32_t)(b>=0?b/65536:-((-b+65535)/65536));
#endif
}
static inline __attribute__((always_inline)) void accumulate(const uint32_t *samples,const int32_t *c,unsigned count,int32_t *left,int32_t *right){
    unsigned k=0;
    for(;k+4<=count;k+=4){
        pair_mac(left,right,c[k],samples[k]);pair_mac(left,right,c[k+1],samples[k+1]);
        pair_mac(left,right,c[k+2],samples[k+2]);pair_mac(left,right,c[k+3],samples[k+3]);
    }
    for(;k<count;k++)pair_mac(left,right,c[k],samples[k]);
}
static void interpolate(const sample_rate *s,int16_t *output){
    const int32_t *c;
    if(s->rate==48000)c=fir_down[s->phase/300u];
    else c=fir_common[s->phase%100u==0?s->phase/100u:440u+s->phase/11025u];
    unsigned begin=s->source_index<47?(unsigned)(47-s->source_index):0;
    uint64_t valid=s->input_frames-s->source_index+47;
    unsigned end=valid<96?(unsigned)valid:96;
    unsigned index=(unsigned)(s->source_index+begin-47)&127u;
    unsigned count=end-begin,first=128u-index;if(first>count)first=count;
    int32_t left=0,right=0;c+=begin;
    accumulate(s->history+index,c,first,&left,&right);
    accumulate(s->history,c+first,count-first,&left,&right);
    output[0]=quantize(left);output[1]=quantize(right);
}
size_t sample_rate_process(sample_rate *s,const int16_t *input,size_t frames,
                          size_t *consumed,int16_t *output,size_t capacity,bool end){
    if(!consumed)return 0;
    *consumed=0;
    if(!s||!s->rate||(!input&&frames)||(!output&&capacity)||(end&&frames))return 0;
    if(end)s->ended=true;
    if(s->ended&&frames)return 0;
    if(s->rate==44100){
        size_t count=frames<capacity?frames:capacity;
        for(size_t i=0;i<count;i++){
            output[2*i]=input[i*s->channels];
            output[2*i+1]=input[i*s->channels+s->channels-1];
        }
        *consumed=count;s->input_frames+=count;s->output_frames+=count;s->source_index+=count;
        return count;
    }
    size_t produced=0;
    while(produced<capacity){
        bool ready=s->ended?s->source_index<s->input_frames:s->source_index+48<s->input_frames;
        if(ready){
            interpolate(s,output+2*produced);produced++;s->output_frames++;
            s->phase+=s->rate;s->source_index+=s->phase/44100u;s->phase%=44100u;
        }else if(*consumed<frames){
            size_t i=*consumed;
            s->history[s->input_frames&127u]=(uint16_t)input[i*s->channels]|
                ((uint32_t)(uint16_t)input[i*s->channels+s->channels-1]<<16);
            s->input_frames++;(*consumed)++;
        }else break;
    }
    return produced;
}
bool sample_rate_finished(const sample_rate *s){
    return s&&s->rate&&s->ended&&s->source_index>=s->input_frames;
}
