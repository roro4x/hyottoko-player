/* SPDX-License-Identifier: BSD-3-Clause */
#include "bt_pcm.h"
#include <string.h>
_Static_assert((BT_PCM_FRAMES&(BT_PCM_FRAMES-1))==0,"power-of-two ring");
void bt_pcm_init(bt_pcm_ring *q){
    atomic_init(&q->write,0);atomic_init(&q->read,0);
    atomic_init(&q->discard_request,0);atomic_init(&q->discard_ack,0);
    atomic_init(&q->flush_version,0);
}
size_t bt_pcm_push(bt_pcm_ring *q,const int16_t *src,size_t frames,unsigned ch){
    if(!src||(ch!=1&&ch!=2))return 0;
    uint32_t w=atomic_load_explicit(&q->write,memory_order_relaxed);
    uint32_t r=atomic_load_explicit(&q->read,memory_order_acquire);
    uint32_t used=w-r;
    if(used>BT_PCM_FRAMES)return 0;
    size_t n=BT_PCM_FRAMES-used;if(n>frames)n=frames;
    for(size_t i=0;i<n;i++){
        size_t k=(w+(uint32_t)i)&(BT_PCM_FRAMES-1);
        q->samples[k][0]=src[i*ch];q->samples[k][1]=src[i*ch+(ch==2)];
    }
    atomic_store_explicit(&q->write,w+(uint32_t)n,memory_order_release);return n;
}
size_t bt_pcm_read(bt_pcm_ring *q,uint8_t *dst,size_t frames){
    if(!dst||frames>SIZE_MAX/4)return 0;
    uint32_t r=atomic_load_explicit(&q->read,memory_order_relaxed);
    uint32_t w=atomic_load_explicit(&q->write,memory_order_acquire);
    size_t n=w-r;if(n>BT_PCM_FRAMES)n=0;if(n>frames)n=frames;
    for(size_t i=0;i<n;i++)for(unsigned c=0;c<2;c++){
        uint16_t x=(uint16_t)q->samples[(r+(uint32_t)i)&(BT_PCM_FRAMES-1)][c];
        dst[i*4+c*2]=(uint8_t)x;dst[i*4+c*2+1]=(uint8_t)(x>>8);
    }
    memset(dst+n*4,0,(frames-n)*4);
    atomic_store_explicit(&q->read,r+(uint32_t)n,memory_order_release);return n;
}
void bt_pcm_flush(bt_pcm_ring *q){
    atomic_fetch_add_explicit(&q->flush_version,1,memory_order_acq_rel);
    uint32_t request=atomic_load_explicit(&q->discard_request,memory_order_acquire);
    uint32_t w=atomic_load_explicit(&q->write,memory_order_acquire);
    atomic_store_explicit(&q->read,w,memory_order_release);
    atomic_fetch_add_explicit(&q->flush_version,1,memory_order_release);
    atomic_store_explicit(&q->discard_ack,request,memory_order_release);
}
void bt_pcm_request_discard(bt_pcm_ring *q){atomic_fetch_add_explicit(&q->discard_request,1,memory_order_release);}
int bt_pcm_discard_pending(bt_pcm_ring *q){
    return atomic_load_explicit(&q->discard_request,memory_order_acquire)!=
        atomic_load_explicit(&q->discard_ack,memory_order_acquire);
}
int bt_pcm_service_discard(bt_pcm_ring *q){
    if(!bt_pcm_discard_pending(q))return 0;
    bt_pcm_flush(q);return 1;
}
