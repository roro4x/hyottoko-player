/* SPDX-License-Identifier: BSD-3-Clause */
#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "bt_pcm.h"
static bt_pcm_ring q;
static int16_t src[BT_PCM_FRAMES*2];
static uint8_t out[BT_PCM_FRAMES*4+16];
static uint16_t little(const uint8_t *p){return (uint16_t)(p[0]|(uint16_t)p[1]<<8);}
static int16_t pattern(uint32_t n){return (int16_t)(uint16_t)(n*73u+0x8123u);}
static void boundaries(void){
    bt_pcm_init(&q);
    memset(out,0xcc,sizeof(out));assert(bt_pcm_read(&q,out,9)==0);
    for(unsigned i=0;i<36;i++)assert(out[i]==0);assert(out[36]==0xcc);
    assert(bt_pcm_push(&q,NULL,4,2)==0);assert(bt_pcm_push(&q,src,4,3)==0);
    assert(bt_pcm_read(&q,NULL,4)==0);
    for(unsigned i=0;i<BT_PCM_FRAMES*2;i++)src[i]=pattern(i);
    assert(bt_pcm_push(&q,src,BT_PCM_FRAMES+3,2)==BT_PCM_FRAMES);
    assert(bt_pcm_push(&q,src,1,1)==0);
    memset(out,0xcc,sizeof(out));assert(bt_pcm_read(&q,out,BT_PCM_FRAMES)==BT_PCM_FRAMES);
    for(unsigned i=0;i<BT_PCM_FRAMES*2;i++)assert(little(out+i*2)==(uint16_t)src[i]);
    assert(out[BT_PCM_FRAMES*4]==0xcc);
    atomic_store(&q.write,UINT32_MAX-12);atomic_store(&q.read,UINT32_MAX-12);
    for(unsigned ch=1;ch<=2;ch++){
        assert(bt_pcm_push(&q,src,31,ch)==31);
        memset(out,0xcc,sizeof(out));assert(bt_pcm_read(&q,out,39)==31);
        for(unsigned i=0;i<31;i++)for(unsigned c=0;c<2;c++)
            assert(little(out+i*4+c*2)==(uint16_t)src[i*ch+(ch==2?c:0)]);
        for(unsigned i=31*4;i<39*4;i++)assert(out[i]==0);
        assert(out[39*4]==0xcc);
    }
    assert(bt_pcm_push(&q,src,123,2)==123);bt_pcm_flush(&q);
    assert(bt_pcm_read(&q,out,123)==0);
    assert(bt_pcm_push(&q,src,7,2)==7);assert(bt_pcm_read(&q,out,7)==7);
    for(unsigned i=0;i<14;i++)assert(little(out+i*2)==(uint16_t)src[i]);
}
#define CONCURRENT_FRAMES 300001u
static void *producer(void *unused){
    (void)unused;uint32_t pos=0;int16_t samples[97*2];
    while(pos<CONCURRENT_FRAMES){
        unsigned n=97;if(n>CONCURRENT_FRAMES-pos)n=CONCURRENT_FRAMES-pos;
        for(unsigned i=0;i<n;i++){samples[i*2]=pattern((pos+i)*2);samples[i*2+1]=pattern((pos+i)*2+1);}
        size_t put=bt_pcm_push(&q,samples,n,2);pos+=(uint32_t)put;if(!put)sched_yield();
    }
    return NULL;
}
static void concurrent(void){
    bt_pcm_init(&q);atomic_store(&q.write,UINT32_MAX-200);atomic_store(&q.read,UINT32_MAX-200);
    pthread_t t;assert(pthread_create(&t,NULL,producer,NULL)==0);
    uint32_t pos=0;uint8_t bytes[113*4];
    while(pos<CONCURRENT_FRAMES){
        memset(bytes,0xa5,sizeof(bytes));size_t got=bt_pcm_read(&q,bytes,113);
        for(unsigned i=0;i<got;i++)for(unsigned c=0;c<2;c++)
            assert(little(bytes+i*4+c*2)==(uint16_t)pattern((pos+i)*2+c));
        for(size_t i=got*4;i<sizeof(bytes);i++)assert(bytes[i]==0);
        pos+=(uint32_t)got;if(!got)sched_yield();
    }
    assert(pthread_join(t,NULL)==0);assert(atomic_load(&q.read)==atomic_load(&q.write));
}
static _Atomic(int) switch_done;
static void *switch_producer(void *unused){
    (void)unused;int16_t samples[74];
    for(int generation=1;generation<=2000;generation++){
        for(unsigned i=0;i<74;i++)samples[i]=(int16_t)generation;
        while(bt_pcm_push(&q,samples,37,2)!=37)sched_yield();
        bt_pcm_request_discard(&q);
        while(bt_pcm_discard_pending(&q))sched_yield();
    }
    samples[0]=samples[1]=3000;
    assert(bt_pcm_push(&q,samples,1,2)==1);
    atomic_store(&switch_done,1);return NULL;
}
static void track_switches(void){
    bt_pcm_init(&q);atomic_init(&switch_done,0);
    atomic_store(&q.discard_request,UINT32_MAX-10);atomic_store(&q.discard_ack,UINT32_MAX-10);
    pthread_t t;assert(pthread_create(&t,NULL,switch_producer,NULL)==0);
    uint8_t bytes[53*4];uint16_t last=0;
    while(!atomic_load(&switch_done)||atomic_load(&q.read)!=atomic_load(&q.write)){
        bt_pcm_service_discard(&q);
        size_t got=bt_pcm_read(&q,bytes,53);
        for(size_t i=0;i<got;i++){
            uint16_t value=little(bytes+i*4);assert(value==little(bytes+i*4+2));
            assert(value>=last);last=value;
        }
        sched_yield();
    }
    assert(pthread_join(t,NULL)==0);assert(last==3000);assert(!bt_pcm_discard_pending(&q));
}
int main(void){boundaries();concurrent();track_switches();puts("BT PCM: boundaries, endian, mono, silence, flush, counter wrap, 300001-frame SPSC and 2000 acknowledged track discards PASS");}
