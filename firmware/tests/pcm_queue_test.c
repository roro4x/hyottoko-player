/* SPDX-License-Identifier: BSD-3-Clause */
#include "pcm_queue.h"
#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static pcm_queue q;
static uint32_t words[PCM_BLOCK_WORDS];
static void check(unsigned frames,unsigned channels,const int16_t *src) {
    for(unsigned i=0;i<PCM_BLOCK_FRAMES;i++) {
        uint16_t l=i<frames?(uint16_t)src[i*channels]:0;
        uint16_t r=i<frames?(uint16_t)src[i*channels+(channels==2)]:0;
        assert(words[4*i]==(uint32_t)l<<16);assert(words[4*i+2]==(uint32_t)r<<16);
        assert(!words[4*i+1]&&!words[4*i+3]);
    }
}
static void *producer(void *unused) {
    (void)unused;int16_t s[1024];
    for(unsigned n=0;n<12000;n++) {
        unsigned frames=n%512+1;
        for(unsigned i=0;i<frames;i++){s[2*i]=(int16_t)n;s[2*i+1]=(int16_t)~n;}
        while(!pcm_queue_push(&q,s,frames,2))sched_yield();
    }
    return NULL;
}
static void *consumer(void *unused) {
    (void)unused;uint32_t dst[PCM_BLOCK_WORDS];
    for(unsigned n=0;n<12000;) {
        unsigned frames;
        if(!pcm_queue_pop(&q,dst,&frames)){
            assert(!frames);for(unsigned i=0;i<PCM_BLOCK_WORDS;i++)assert(!dst[i]);sched_yield();continue;
        }
        assert(frames==n%512+1);
        for(unsigned i=0;i<512;i++) {
            assert(dst[4*i]==(i<frames?(uint32_t)(uint16_t)n<<16:0));
            assert(dst[4*i+2]==(i<frames?(uint32_t)(uint16_t)~n<<16:0));
            assert(!dst[4*i+1]&&!dst[4*i+3]);
        }
        n++;
    }
    return NULL;
}
int main(int argc,char **argv) {
    int16_t s[1024];for(unsigned i=0;i<1024;i++)s[i]=(int16_t)(i*7919);
    pcm_queue_init(&q);unsigned frames;
    memset(words,0xff,sizeof words);assert(!pcm_queue_pop(&q,words,&frames));check(0,2,s);
    assert(!pcm_queue_push(&q,s,513,2)&&!pcm_queue_push(&q,s,0,2)&&!pcm_queue_push(&q,s,512,3));
    assert(!pcm_queue_push(&q,NULL,1,1)&&!pcm_queue_push(NULL,s,1,1));
    for(unsigned channels=1;channels<=2;channels++)for(unsigned n=1;n<=512;n++) {
        assert(pcm_queue_push(&q,s,n,channels));assert(pcm_queue_pop(&q,words,&frames));assert(frames==n);check(n,channels,s);
    }
    for(unsigned i=0;i<4;i++)assert(pcm_queue_push(&q,s,512,2));
    assert(!pcm_queue_push(&q,s,512,2));
    for(unsigned i=0;i<4;i++){assert(pcm_queue_pop(&q,words,&frames));check(512,2,s);}
    /* Crossing UINT32 wrap, preserving bounded occupancy arithmetic. */
    atomic_store(&q.read_index,UINT32_MAX-2);atomic_store(&q.write_index,UINT32_MAX-2);
    for(unsigned i=0;i<8;i++){assert(pcm_queue_push(&q,s,512,2));assert(pcm_queue_pop(&q,words,&frames));check(512,2,s);}
    pcm_queue_init(&q);pthread_t p,c;assert(!pthread_create(&p,NULL,producer,NULL));assert(!pthread_create(&c,NULL,consumer,NULL));
    assert(!pthread_join(p,NULL)&&!pthread_join(c,NULL));
    /* Existing independently decoded MP3 fixtures cross the actual pack/queue
     * boundary, including signed extremes, mono expansion and final padding. */
    if(argc==4) {
        FILE *in=fopen(argv[1],"rb"),*out=fopen(argv[2],"wb");assert(in&&out);
        unsigned channels=(unsigned)atoi(argv[3]);assert(channels==1||channels==2);size_t count;
        while((count=fread(s,sizeof(*s),512*channels,in))) {
            assert(count%channels==0);assert(pcm_queue_push(&q,s,(unsigned)count/channels,channels));
            assert(pcm_queue_pop(&q,words,&frames));check(frames,channels,s);
            for(unsigned i=0;i<frames;i++) {
                int16_t pair[2]={(int16_t)(uint16_t)(words[4*i]>>16),(int16_t)(uint16_t)(words[4*i+2]>>16)};
                assert(fwrite(pair,sizeof(*pair),2,out)==2);
            }
        }
        assert(!ferror(in));assert(!fclose(in)&&!fclose(out));
    } else assert(argc==1);
    puts("PASS: queue full/empty, 1024 sizes/mono-stereo, counter wrap,12000 concurrent blocks, signed packing/padding");
}
