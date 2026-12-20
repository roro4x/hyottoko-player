/* SPDX-License-Identifier: BSD-3-Clause */
#include "audio_file.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct {const uint8_t *input;size_t bytes,pos,chunk,words,reads,attempts,fail_read;bool block;int16_t output[2000000];} model;
static audio_file engine;
static bool read_bytes(void *ctx,uint8_t *out,size_t capacity,size_t *got) {
    model *m=ctx;if(++m->reads==m->fail_read)return false;
    size_t n=m->bytes-m->pos;if(n>capacity)n=capacity;if(n>m->chunk)n=m->chunk;
    memcpy(out,m->input+m->pos,n);m->pos+=n;*got=n;return true;
}
static bool emit(void *ctx,const int16_t *pcm,unsigned frames) {
    model *m=ctx;m->attempts++;
    if(m->block&&m->attempts%3!=0)return false;
    assert(frames&&frames<=256&&m->words+2*frames<=2000000);
    memcpy(m->output+m->words,pcm,4*frames);m->words+=2*frames;return true;
}
static unsigned run(model *m) {
    af_io io={m,read_bytes,emit};assert(af_init(&engine,&io));
    for(unsigned step=0;step<1000000;step++) {
        unsigned result=af_step(&engine);
        if(result==AF_DONE||result==AF_ERROR)return result;
    }
    assert(!"No progress bound exceeded");return 0;
}
static model a,b;
int main(int argc,char **argv) {
    assert(argc==3);FILE *f=fopen(argv[1],"rb");assert(f);
    assert(!fseek(f,0,SEEK_END));long size=ftell(f);assert(size>0&&size<=1048576);rewind(f);
    uint8_t *input=malloc((size_t)size);assert(input);size_t bytes=fread(input,1,(size_t)size,f);assert(bytes==(size_t)size&&!ferror(f));fclose(f);
    a=(model){.input=input,.bytes=bytes,.chunk=16384};assert(run(&a)==AF_DONE);
    uint64_t decoded=engine.decoded_total,output=engine.output_total;
    unsigned rate=engine.converter.rate,channels=engine.converter.channels;
    assert(output==(decoded*44100+engine.converter.rate-1)/engine.converter.rate);
    assert(a.words==output*2&&output>0);
    for(unsigned mode=0;mode<3;mode++) {
        b=(model){.input=input,.bytes=bytes,.chunk=mode==0?1:mode==1?37:4096,.block=true};
        assert(run(&b)==AF_DONE&&b.words==a.words&&!memcmp(a.output,b.output,a.words*2));
        assert(af_step(&engine)==AF_DONE);size_t reads=b.reads,words=b.words;
        assert(af_step(&engine)==AF_DONE&&reads==b.reads&&words==b.words);
    }
    b=(model){.input=input,.bytes=bytes,.chunk=512,.fail_read=3};assert(run(&b)==AF_ERROR&&engine.error==AF_IO);
    size_t reads=b.reads;assert(af_step(&engine)==AF_ERROR&&b.reads==reads);
    b=(model){.input=input,.bytes=0,.chunk=512};assert(run(&b)==AF_ERROR&&engine.error==AF_FORMAT);
    f=fopen(argv[2],"wb");assert(f&&fwrite(a.output,2,a.words,f)==a.words);fclose(f);
    printf("PCM file engine PASS: bytes=%zu decoded=%llu output=%llu rate=%u channels=%u; tiny reads/backpressure/EOF/IO/empty\n",bytes,(unsigned long long)decoded,(unsigned long long)output,rate,channels);
    free(input);return 0;
}
