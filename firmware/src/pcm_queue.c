/* SPDX-License-Identifier: BSD-3-Clause */
#include "pcm_queue.h"
#include <string.h>
_Static_assert(sizeof(uint32_t)==4,"I2S words must be32bits");
_Static_assert(ATOMIC_INT_LOCK_FREE==2,"Queue requires lock-free atomic32 loads/stores");
void pcm_queue_init(pcm_queue *q) {
    memset(q->words,0,sizeof q->words);memset(q->frames,0,sizeof q->frames);
    atomic_init(&q->write_index,0);atomic_init(&q->read_index,0);
}
bool pcm_queue_push(pcm_queue *q,const int16_t *s,unsigned frames,unsigned channels) {
    if(!q||!s||!frames||frames>PCM_BLOCK_FRAMES||(channels!=1&&channels!=2))return false;
    uint32_t w=atomic_load_explicit(&q->write_index,memory_order_relaxed);
    uint32_t r=atomic_load_explicit(&q->read_index,memory_order_acquire);
    if((uint32_t)(w-r)>=PCM_QUEUE_BLOCKS)return false;
    unsigned slot=w%PCM_QUEUE_BLOCKS;uint32_t *dst=q->words[slot];
    memset(dst,0,PCM_BLOCK_WORDS*sizeof(*dst));
    for(unsigned i=0;i<frames;i++) {
        dst[4*i]=(uint32_t)(uint16_t)s[i*channels]<<16;
        dst[4*i+2]=(uint32_t)(uint16_t)s[i*channels+(channels==2)]<<16;
    }
    q->frames[slot]=(uint16_t)frames;
    atomic_store_explicit(&q->write_index,w+1,memory_order_release);return true;
}
bool pcm_queue_pop(pcm_queue *q,uint32_t out[PCM_BLOCK_WORDS],unsigned *frames) {
    if(!out||!frames)return false;
    *frames=0;
    if(!q){memset(out,0,PCM_BLOCK_WORDS*sizeof(*out));return false;}
    uint32_t r=atomic_load_explicit(&q->read_index,memory_order_relaxed);
    uint32_t w=atomic_load_explicit(&q->write_index,memory_order_acquire);
    if(r==w){memset(out,0,PCM_BLOCK_WORDS*sizeof(*out));return false;}
    unsigned slot=r%PCM_QUEUE_BLOCKS;
    memcpy(out,q->words[slot],PCM_BLOCK_WORDS*sizeof(*out));*frames=q->frames[slot];
    atomic_store_explicit(&q->read_index,r+1,memory_order_release);return true;
}
