/* SPDX-License-Identifier: BSD-3-Clause */
#include "pcm_queue.h"
#include <stddef.h>
_Static_assert(ATOMIC_INT_LOCK_FREE==2,"IRQ queue requires lock-free 32-bit atomics");
_Static_assert(sizeof(uint32_t)==sizeof(unsigned),"atomic width");
_Static_assert((HY_PCM_BLOCKS&(HY_PCM_BLOCKS-1))==0,"index wrap requires power-of-two capacity");
void hy_pcm_queue_init(hy_pcm_queue *q) {
    atomic_init(&q->written,0);atomic_init(&q->read,0);
}
unsigned hy_pcm_queue_count(hy_pcm_queue *q) {
    uint32_t r=atomic_load_explicit(&q->read,memory_order_acquire);
    uint32_t w=atomic_load_explicit(&q->written,memory_order_acquire);
    return (unsigned)(w-r);
}
bool hy_pcm_queue_push(hy_pcm_queue *q,const int16_t *s,unsigned frames,unsigned channels) {
    if(!q||!s||!frames||frames>HY_PCM_FRAMES||(channels!=1&&channels!=2))return false;
    uint32_t w=atomic_load_explicit(&q->written,memory_order_relaxed);
    uint32_t r=atomic_load_explicit(&q->read,memory_order_acquire);
    if((uint32_t)(w-r)>=HY_PCM_BLOCKS)return false;
    unsigned slot=w%HY_PCM_BLOCKS;int16_t *p=q->samples[slot];
    for(unsigned i=0;i<HY_PCM_FRAMES;i++) {
        p[2*i]=i<frames?s[i*channels]:0;
        p[2*i+1]=i<frames?s[i*channels+(channels==2)]:0;
    }
    q->frames[slot]=(uint16_t)frames;
    atomic_store_explicit(&q->written,w+1,memory_order_release);return true;
}
const int16_t *hy_pcm_queue_front(hy_pcm_queue *q,unsigned *frames) {
    if(!q||!frames)return NULL;
    uint32_t r=atomic_load_explicit(&q->read,memory_order_relaxed);
    uint32_t w=atomic_load_explicit(&q->written,memory_order_acquire);
    if(r==w){*frames=0;return NULL;}
    *frames=q->frames[r%HY_PCM_BLOCKS];return q->samples[r%HY_PCM_BLOCKS];
}
bool hy_pcm_queue_release(hy_pcm_queue *q) {
    if(!q)return false;
    uint32_t r=atomic_load_explicit(&q->read,memory_order_relaxed);
    uint32_t w=atomic_load_explicit(&q->written,memory_order_acquire);
    if(r==w)return false;
    atomic_store_explicit(&q->read,r+1,memory_order_release);return true;
}
