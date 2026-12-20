/* SPDX-License-Identifier: BSD-3-Clause */
#include "sample_rate.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <stddef.h>
extern bool reference_init(void *,unsigned,unsigned);
extern size_t reference_process(void *,const int16_t *,size_t,size_t *,int16_t *,size_t,bool);
extern bool reference_finished(const void *);
static bool optimized_init(void *s,unsigned r,unsigned c){return sample_rate_init(s,r,c);}
static size_t optimized_process(void *s,const int16_t *in,size_t n,size_t *used,int16_t *out,size_t cap,bool end){return sample_rate_process(s,in,n,used,out,cap,end);}
static bool optimized_finished(const void *s){return sample_rate_finished(s);}
static int16_t input[10000],a[60000],b[60000];
static size_t convert(unsigned rate,unsigned channels,int16_t *out,bool reference) {
    union {max_align_t alignment;unsigned char bytes[2048];} state;
    _Static_assert(sizeof(sample_rate)<=2048,"opaque state capacity");
    assert((reference?reference_init:optimized_init)(&state,rate,channels));
    size_t at=0,used,total=0;
    while(at<5000) {
        size_t n=5000-at;if(n>17)n=17;
        size_t got=(reference?reference_process:optimized_process)(&state,input+at*channels,n,&used,out+2*total,81,false);
        assert(used||got);at+=used;total+=got;
    }
    while(!(reference?reference_finished:optimized_finished)(&state)) {
        size_t got=(reference?reference_process:optimized_process)(&state,0,0,&used,out+2*total,81,true);
        total+=got;
    }
    return total;
}
int main(void) {
    unsigned rates[]={8000,11025,12000,16000,22050,24000,32000,44100,48000};unsigned max=0;
    uint32_t noise=0x496;
    for(unsigned r=0;r<9;r++)for(unsigned ch=1;ch<=2;ch++) {
        for(unsigned i=0;i<5000*ch;i++){noise=1664525u*noise+1013904223u;input[i]=(int16_t)(noise>>16);}
        size_t na=convert(rates[r],ch,a,true),nb=convert(rates[r],ch,b,false);assert(na==nb);
        for(size_t i=0;i<2*na;i++){unsigned error=(unsigned)abs((int)a[i]-b[i]);if(error>max)max=error;assert(error<=2);}
    }
    printf("FIR cache vs frozen reference PASS:9 rates x mono/stereo x5000 inputs, max_abs_error=%u LSB\n",max);return 0;
}
