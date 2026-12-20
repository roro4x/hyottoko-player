/* SPDX-License-Identifier: BSD-3-Clause
 * Streaming rational-rate FIR interpolation; coefficient tables stay const.
 */
#include "sample_rate.h"
#include <string.h>
#include "sample_rate_coeffs.h"
bool sample_rate_init(sample_rate *s,unsigned rate,unsigned channels){
    if(!s)return false;
    memset(s,0,sizeof(*s));
    bool supported=rate==8000||rate==11025||rate==12000||rate==16000||rate==22050||
        rate==24000||rate==32000||rate==44100||rate==48000;
    if(!supported||(channels!=1&&channels!=2))return false;
    s->rate=rate;s->channels=channels;return true;
}
static int16_t quantize(float value){
    if(value>=32767.0f)return 32767;
    if(value<=-32768.0f)return -32768;
    return (int16_t)(value+(value>=0?.5f:-.5f));
}
static void interpolate(const sample_rate *s,int16_t *output){
    unsigned scaled=s->phase*64u,index=scaled/44100u;
    float blend=(float)(scaled%44100u)*(1.0f/44100.0f);
    const float *a=rate_coeffs[s->rate==48000][index],*b=rate_coeffs[s->rate==48000][index+1];
    float left=0,right=0;
    for(unsigned k=0;k<96;k++){
        /* Avoid unsigned subtraction before the beginning of the stream. */
        if(s->source_index+k<47)continue;
        uint64_t n=s->source_index+k-47;
        if(n>=s->input_frames)continue;
        float c=a[k]+blend*(b[k]-a[k]);
        left+=c*s->history[n&127u][0];right+=c*s->history[n&127u][1];
    }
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
            s->history[s->input_frames&127u][0]=input[i*s->channels];
            s->history[s->input_frames&127u][1]=input[i*s->channels+s->channels-1];
            s->input_frames++;(*consumed)++;
        }else break;
    }
    return produced;
}
bool sample_rate_finished(const sample_rate *s){
    return s&&s->rate&&s->ended&&s->source_index>=s->input_frames;
}
